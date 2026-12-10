"""Measures extraction and flags against labelled updates.

    python -m app.evals.run_eval --truth ../data/labels/updates_truth.json --flags ../data/labels/expected_flags.json

Extraction: per metric, the share of labelled values the agent stored within 1% (and how many
values it stored that the update never stated). Flags: precision and recall of flag kinds
per company. Reads predictions from the database after a run.
"""

import argparse
import json
import sys
from collections import defaultdict
from pathlib import Path

from app.config import REPO_ROOT


def extraction(truth: dict, stored: dict) -> dict:
    """stored: {(company_lower, month, metric): value}"""
    hit, total, extra = defaultdict(int), defaultdict(int), 0
    expected_keys = set()
    for t in truth.values():
        for m in t["metrics"]:
            key = (t["company_name"].lower(), t["month"], m["name"])
            expected_keys.add(key)
            total[m["name"]] += 1
            got = stored.get(key)
            if got is not None and abs(got - m["value"]) <= 0.01 * max(abs(m["value"]), 1):
                hit[m["name"]] += 1
    extra = sum(1 for k in stored if k not in expected_keys)
    return {"accuracy_by_metric": {k: round(hit[k] / total[k], 3) for k in total}, "overall": round(sum(hit.values()) / sum(total.values()), 3), "unstated_values_stored": extra}


def flag_scores(expected: dict, got: dict) -> dict:
    tp = fp = fn = 0
    for company, kinds in expected.items():
        e, g = set(kinds), set(got.get(company, []))
        tp, fp, fn = tp + len(e & g), fp + len(g - e), fn + len(e - g)
    return {"precision": round(tp / (tp + fp), 3) if tp + fp else 1.0, "recall": round(tp / (tp + fn), 3) if tp + fn else 1.0, "tp": tp, "fp": fp, "fn": fn}


def from_db() -> tuple[dict, dict]:
    from sqlalchemy import select

    from app.db import session_scope
    from app.models import Company, Flag, Metric

    stored, flags = {}, defaultdict(list)
    with session_scope() as db:
        names = {c.id: c.name for c in db.scalars(select(Company))}
        for m in db.scalars(select(Metric)):
            stored[(names[m.company_id].lower(), m.month, m.name)] = m.value
        for f in db.scalars(select(Flag)):
            flags[names[f.company_id]].append(f.kind)
    return stored, dict(flags)


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--truth", type=Path, required=True)
    p.add_argument("--flags", type=Path, required=True)
    p.add_argument("--min-accuracy", type=float)
    p.add_argument("--out", type=Path, default=REPO_ROOT / "data" / "eval_report.json")
    args = p.parse_args(argv)
    truth = json.loads(args.truth.read_text(encoding="utf-8"))
    exp = json.loads(args.flags.read_text(encoding="utf-8"))
    stored, flags = from_db()
    report = {"synthetic_labels": "synthetic" in args.truth.name.lower(), "updates": len(truth), "extraction": extraction(truth, stored), "flags": flag_scores(exp["flags"], flags)}
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(report, indent=2), encoding="utf-8")
    if report["synthetic_labels"]:
        print("NOTE: labels are SYNTHETIC fixtures; numbers say nothing about real founder updates.")
    print(json.dumps({k: v for k, v in report.items() if k != "synthetic_labels"}, indent=2))
    if args.min_accuracy is not None and report["extraction"]["overall"] < args.min_accuracy:
        print(f"FAIL: extraction accuracy below {args.min_accuracy}")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
