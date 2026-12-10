"""Generates six months of founder updates for six fictional startups.

Every company, founder and number is invented. Each company follows a pattern the flag
rules should catch (or not): steady growth, a runway crunch, flat revenue, a sudden drop,
going silent, and burn outpacing revenue. Writing styles vary on purpose (lakh vs rupees,
a percentage instead of a figure) to test the extraction agent.

Writes data/fixtures/updates/*.json and data/labels/updates_truth_SYNTHETIC.json
(the metrics and asks each update states, with the quotes) and
data/labels/expected_flags_SYNTHETIC.json (flags as of 2026-12-10).
"""

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "data" / "fixtures" / "updates"
LABELS = ROOT / "data" / "labels"
MONTHS = ["2026-06", "2026-07", "2026-08", "2026-09", "2026-10", "2026-11"]
NAMES = {"2026-06": "June", "2026-07": "July", "2026-08": "August", "2026-09": "September", "2026-10": "October", "2026-11": "November"}
SENT = {"2026-06": "2026-07-04", "2026-07": "2026-08-03", "2026-08": "2026-09-05", "2026-09": "2026-10-04", "2026-10": "2026-11-03", "2026-11": "2026-12-04"}


def lakh(v: float) -> str:
    return f"Rs {v / 1e5:.1f} lakh"


def rupees(v: float) -> str:
    """Indian digit grouping: 1150000 -> Rs 11,50,000."""
    digits = str(int(v))
    head, tail = digits[:-3], digits[-3:]
    groups = []
    while len(head) > 2:
        groups.insert(0, head[-2:])
        head = head[:-2]
    if head:
        groups.insert(0, head)
    return "Rs " + ",".join(groups + [tail]) if groups else f"Rs {tail}"


COMPANIES = [
    {"name": "FarmFresh Routes", "sector": "agritech", "email": "kavya@farmfresh.example", "style": "lakh",
     "revenue": [3.1e5, 3.6e5, 4.2e5, 4.9e5, 5.6e5, 6.4e5], "burn": [6e5, 6.2e5, 6.3e5, 6.5e5, 6.6e5, 6.8e5], "cash": [95e5, 89e5, 83e5, 77e5, 71e5, 65e5], "headcount": [9, 9, 10, 11, 11, 12],
     "asks": {"2026-11": ("sales_intros", "Intros to procurement heads at two Chennai hotel chains", "intros to procurement heads at hotel chains in Chennai")}},
    {"name": "Kavach Health", "sector": "healthtech", "email": "arun@kavach.example", "style": "rupees",
     "revenue": [1.2e5, 1.3e5, 1.3e5, 1.5e5, 1.6e5, 1.7e5], "burn": [9e5, 9.5e5, 10e5, 10.5e5, 11e5, 11.5e5], "cash": [70e5, 61e5, 51e5, 41e5, 30e5, 19e5], "headcount": [14, 14, 15, 15, 15, 15],
     "asks": {"2026-10": ("regulatory", "Help with CDSCO class B registration for the monitor", "help with our CDSCO class B registration"), "2026-11": ("fundraising", "Bridge round of Rs 1 crore from angels", "raising a bridge of Rs 1 crore from angels")}},
    {"name": "LedgerLeaf", "sector": "fintech", "email": "neha@ledgerleaf.example", "style": "lakh",
     "revenue": [8.0e5, 8.6e5, 8.7e5, 8.75e5, 8.8e5, 8.85e5], "burn": [7e5, 7.1e5, 7.1e5, 7.2e5, 7.2e5, 7.3e5], "cash": [150e5, 143e5, 136e5, 129e5, 122e5, 115e5], "headcount": [12, 12, 12, 13, 13, 13],
     "asks": {"2026-11": ("hiring", "Hire a senior backend engineer who has built payment reconciliation", "a senior backend engineer who has built payment reconciliation")}},
    {"name": "SolarSaathi", "sector": "climate", "email": "imran@solarsaathi.example", "style": "rupees",
     "revenue": [5.0e5, 5.5e5, 6.1e5, 6.8e5, 7.2e5, 5.2e5], "burn": [5e5, 5.2e5, 5.3e5, 5.5e5, 5.6e5, 5.8e5], "cash": [120e5, 115e5, 110e5, 105e5, 100e5, 94e5], "headcount": [10, 10, 11, 11, 12, 12],
     "asks": {"2026-11": ("go_to_market", "Advice on selling rooftop solar to manufacturing plants after losing two residential channel partners", "selling to manufacturing plants")}},
    {"name": "Shiksha Loop", "sector": "edtech", "email": "ritu@shikshaloop.example", "style": "lakh", "stop_after": "2026-08",
     "revenue": [2.0e5, 2.2e5, 2.3e5], "burn": [4e5, 4.1e5, 4.2e5], "cash": [60e5, 56e5, 52e5], "headcount": [7, 7, 7], "asks": {}},
    {"name": "BuildBuddy", "sector": "saas", "email": "sameer@buildbuddy.example", "style": "pct",
     "revenue": [6.0e5, 6.3e5, 6.5e5, 6.7e5, 6.9e5, 7.1e5], "burn": [8e5, 9e5, 10.2e5, 11.6e5, 13.2e5, 15e5], "cash": [300e5, 291e5, 281e5, 269e5, 256e5, 241e5], "headcount": [15, 17, 19, 22, 25, 28],
     "asks": {"2026-11": ("finance", "Review of the hiring plan against burn", "review our hiring plan against burn")}},
]

EXPECTED_FLAGS = {
    "FarmFresh Routes": [],
    "Kavach Health": ["low_runway"],
    "LedgerLeaf": ["revenue_flat"],
    "SolarSaathi": ["revenue_drop"],
    "Shiksha Loop": ["silent"],
    "BuildBuddy": ["burn_outpacing"],
}


def write_update(c: dict, i: int, month: str) -> tuple[dict, dict]:
    rev, burn, cash, hc = c["revenue"][i], c["burn"][i], c["cash"][i], c["headcount"][i]
    truth = {"company_name": c["name"], "month": month, "metrics": [], "asks": []}
    fmt = lakh if c["style"] == "lakh" else rupees
    lines = [f"Hi all, here is the {c['name']} update for {NAMES[month]} 2026."]

    if c["style"] == "pct" and i > 0:
        growth = (rev - c["revenue"][i - 1]) / c["revenue"][i - 1] * 100
        q = f"Revenue grew {growth:.1f}% over last month"
        lines.append(f"{q}, with three new contractor accounts.")
        truth["metrics"].append({"name": "revenue_inr", "value": rev, "quote": q, "derived_from_previous_month": True})
        fmt = rupees
    else:
        q = f"Revenue for the month was {fmt(rev)}"
        lines.append(f"{q}.")
        truth["metrics"].append({"name": "revenue_inr", "value": round(rev, -3) if c["style"] == "lakh" else rev, "quote": q})

    q = f"net burn of {fmt(burn)}"
    lines.append(f"We had a {q} and closed the month with {fmt(cash)} in the bank.")
    truth["metrics"].append({"name": "burn_inr", "value": round(burn, -3) if fmt is lakh else burn, "quote": q})
    truth["metrics"].append({"name": "cash_inr", "value": round(cash, -3) if fmt is lakh else cash, "quote": f"{fmt(cash)} in the bank"})
    q = f"Team size is now {hc}"
    lines.append(f"{q}.")
    truth["metrics"].append({"name": "headcount", "value": hc, "quote": q})

    if month in c["asks"]:
        cat, text, quote = c["asks"][month]
        lines.append(f"Ask: we would love {quote}.")
        truth["asks"].append({"category": cat, "text": text, "quote": quote})
    lines.append("Thanks for the support!")
    msg = {"id": f"{c['name'].lower().replace(' ', '-')}-{month}", "from": c["email"], "subject": f"{c['name']} update - {NAMES[month]} 2026", "date": SENT[month], "body": "\n".join(lines)}
    return msg, truth


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    LABELS.mkdir(parents=True, exist_ok=True)
    truths, companies = {}, []
    for c in COMPANIES:
        companies.append({"name": c["name"], "sector": c["sector"], "founder_email": c["email"]})
        for i, month in enumerate(MONTHS[: len(c["revenue"])]):
            msg, truth = write_update(c, i, month)
            (OUT / f"{msg['id']}.json").write_text(json.dumps(msg, indent=2), encoding="utf-8")
            truths[msg["id"]] = truth
    (ROOT / "data" / "companies.json").write_text(json.dumps(companies, indent=2), encoding="utf-8")
    (LABELS / "updates_truth_SYNTHETIC.json").write_text(json.dumps(truths, indent=2), encoding="utf-8")
    (LABELS / "expected_flags_SYNTHETIC.json").write_text(json.dumps({"as_of": "2026-12-10", "flags": EXPECTED_FLAGS}, indent=2), encoding="utf-8")
    print(f"wrote {len(truths)} updates")


if __name__ == "__main__":
    main()
