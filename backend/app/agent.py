"""Extraction agent: one founder update in, typed monthly metrics and asks out.

Every number must quote the words that state it, and the quote is checked against the
update with numbers matched exactly, so a misread "Rs 4.2 lakh" cannot be stored as 42 lakh.
The agent can look up the company's earlier months (previous_months tool) to resolve
updates that say "up 20% from last month" without a figure.
"""

import re
from dataclasses import dataclass

from pydantic_ai import Agent, ModelRetry, RunContext

from app.evidence import quote_in_text
from app.llm import get_model
from app.schemas import UpdateReading

INSTRUCTIONS = """You read monthly updates that founders in an incubator send by email.
Extract only numbers the update states: revenue (monthly, INR), burn (monthly net cash
out, INR), cash in bank (INR), headcount, customers. Convert lakh and crore to plain INR.
For each number quote the exact words that state it. If the update gives only a percentage
change, call previous_months and compute the figure only when last month's value is known;
otherwise leave it out. List the founder's asks for help with a category. Never infer a
number the founder did not give."""

MONTH = re.compile(r"^\d{4}-(0[1-9]|1[0-2])$")


@dataclass
class Deps:
    text: str
    history: dict  # company name (lower) -> {month: {metric: value}}


def _build() -> Agent:
    agent = Agent(get_model(), output_type=UpdateReading, deps_type=Deps, instructions=INSTRUCTIONS, retries=3, name="update_reader", defer_model_check=True)

    @agent.tool
    def previous_months(ctx: RunContext[Deps], company_name: str) -> str:
        """Metrics already on record for this company, by month."""
        hist = ctx.deps.history.get(company_name.strip().lower())
        if not hist:
            return "no earlier months on record"
        return "\n".join(f"{m}: " + ", ".join(f"{k}={v:g}" for k, v in sorted(vals.items())) for m, vals in sorted(hist.items()))

    @agent.output_validator
    def numbers_must_be_quoted(ctx: RunContext[Deps], r: UpdateReading) -> UpdateReading:
        problems = []
        if not MONTH.match(r.month):
            problems.append(f"month '{r.month}' must be YYYY-MM")
        names = [m.name for m in r.metrics]
        if len(names) != len(set(names)):
            problems.append("give each metric at most once")
        for m in r.metrics:
            if m.value < 0:
                problems.append(f"{m.name}: values are positive numbers; burn is cash going out")
            if not quote_in_text(m.quote, ctx.deps.text):
                problems.append(f"{m.name}: '{m.quote}' is not in the update; quote it exactly")
        for a in r.asks:
            if not quote_in_text(a.quote, ctx.deps.text):
                problems.append(f"ask '{a.text}': the quote is not in the update")
        if problems:
            raise ModelRetry("\n".join(problems))
        return r

    return agent


def read_update(text: str, header: str, history: dict) -> UpdateReading:
    return _build().run_sync(f"{header}\n\n{text}", deps=Deps(text=text, history=history)).output
