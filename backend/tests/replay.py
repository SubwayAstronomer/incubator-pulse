"""A stand-in model that answers each update with its labelled truth.

It exercises the real agent loop (tool call, output validation, retries) offline. For updates
that give only a growth percentage it first calls previous_months, as the instructions ask.
`corrupt` lets a test make the first answer wrong to check that the validator catches it.
"""

import json

from pydantic_ai.messages import ModelResponse, ToolCallPart, UserPromptPart
from pydantic_ai.models.function import AgentInfo, FunctionModel


class TruthReplay:
    def __init__(self, truth: dict, corrupt: dict | None = None, fail_ids=()):
        self.by_subject = {}
        for msg_id, t in truth.items():
            self.by_subject[msg_id] = t
        self.corrupt = dict(corrupt or {})
        self.fail_ids = set(fail_ids)
        self.current = None
        self.retries, self.tool_calls = [], []
        self.model = FunctionModel(self._fn)

    def _fn(self, messages, info: AgentInfo) -> ModelResponse:
        last = messages[-1]
        first_turn = False
        for part in last.parts:
            if isinstance(part, UserPromptPart):
                first_turn = True
                text = part.content if isinstance(part.content, str) else str(part.content)
                self.current = next(mid for mid, t in self.by_subject.items() if f"{t['company_name']} update" in text and _month_name(t["month"]) in text)
            elif getattr(part, "part_kind", "") == "tool-return" and part.tool_name == info.output_tools[0].name:
                self.retries.append(str(part.content))
        if self.current in self.fail_ids:
            raise RuntimeError("model outage")
        truth = self.by_subject[self.current]
        if first_turn and any(m.get("derived_from_previous_month") for m in truth["metrics"]):
            self.tool_calls.append(("previous_months", truth["company_name"]))
            return ModelResponse(parts=[ToolCallPart("previous_months", {"company_name": truth["company_name"]})])
        payload = {"company_name": truth["company_name"], "month": truth["month"], "highlights": [], "metrics": [{k: m[k] for k in ("name", "value", "quote")} for m in truth["metrics"]], "asks": truth["asks"]}
        if self.current in self.corrupt:
            payload = self.corrupt.pop(self.current)(json.loads(json.dumps(payload)))
        return ModelResponse(parts=[ToolCallPart(info.output_tools[0].name, payload)])


def _month_name(month: str) -> str:
    return {"06": "June", "07": "July", "08": "August", "09": "September", "10": "October", "11": "November", "12": "December"}[month[5:]] + " " + month[:4]
