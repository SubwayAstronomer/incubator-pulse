from datetime import date

from conftest import EXPECTED_FLAGS, TRUTH, UPDATES
from fastapi.testclient import TestClient
from replay import TruthReplay

from app.evals import run_eval
from app.flags import evaluate
from app.llm import set_model_override
from app.matching import Mentor, match
from app.sources import DirectorySource, IncomingUpdate

RULES = {"runway_months_below": 6, "revenue_drop_pct": 20, "revenue_flat_months": 3, "flat_growth_pct": 2, "burn_outpacing_months": 3, "silent_days": 45}
TODAY = "2026-12-10"


def client(model):
    import importlib

    import app.main as main

    importlib.reload(main)
    set_model_override(model.model)
    return TestClient(main.app), main


def test_full_portfolio_run_flags_exactly_the_seeded_problems(env, tmp_path):
    model = TruthReplay(TRUTH)
    with client(model)[0] as c:
        stats = c.post(f"/run?today={TODAY}").json()
        assert stats["read"] == 33 and stats["failed"] == 0

        rows = {r["name"]: r for r in c.get("/portfolio").json()}
        got = {name: sorted(f["kind"] for f in r["flags"]) for name, r in rows.items()}
        assert got == {k: sorted(v) for k, v in EXPECTED_FLAGS["flags"].items()}
        assert rows["Kavach Health"]["runway_months"] == 1.7
        assert c.get("/portfolio").json()[0]["name"] == "Kavach Health"  # high severity first

        # growth-only updates were resolved through the previous_months tool
        assert ("previous_months", "BuildBuddy") in model.tool_calls

        out = tmp_path / "eval.json"
        labels = UPDATES.parents[1] / "labels"
        assert run_eval.main(["--truth", str(labels / "updates_truth_SYNTHETIC.json"), "--flags", str(labels / "expected_flags_SYNTHETIC.json"), "--out", str(out)]) == 0
        import json

        report = json.loads(out.read_text())
        assert report["flags"] == {"precision": 1.0, "recall": 1.0, "tp": 5, "fp": 0, "fn": 0}
        assert report["extraction"]["overall"] == 1.0 and report["extraction"]["unstated_values_stored"] == 0


def test_intro_suggestions_and_approval(env):
    with client(TruthReplay(TRUTH))[0] as c:
        c.post(f"/run?today={TODAY}")
        intros = c.get("/intros").json()
        kavach = [i for i in intros if i["company"] == "Kavach Health"]
        assert {i["mentor"] for i in kavach if i["category"] == "regulatory"} == {"Dr. Sunita Rao"}
        assert all("expertise in" in i["why"] for i in intros)

        first = kavach[0]
        r = c.post(f"/intros/{first['id']}/approve", json={"reviewer": "pm"}).json()
        assert r["status"] == "approved" and "Kavach Health" in r["email_draft"]["subject"]
        assert c.post(f"/intros/{first['id']}/approve", json={"reviewer": "pm"}).status_code == 409
        detail = c.get(f"/companies/{first['company_id']}").json()
        assert any(a["status"] == "matched" for a in detail["asks"])
        assert any(e["event"] == "intro_approved" for e in c.get("/audit").json())


def test_misread_number_is_sent_back(env):
    def tenfold(payload):
        for m in payload["metrics"]:
            if m["name"] == "revenue_inr":
                m["value"] *= 10
                m["quote"] = "Revenue for the month was Rs 36 lakh"
        return payload

    model = TruthReplay(TRUTH, corrupt={"farmfresh-routes-2026-07": tenfold})
    with client(model)[0] as c:
        c.post(f"/run?today={TODAY}")
        assert any("revenue_inr" in r and "not in the update" in r for r in model.retries)
        cid = next(r["id"] for r in c.get("/portfolio").json() if r["name"] == "FarmFresh Routes")
        july = next(s for s in c.get(f"/companies/{cid}").json()["series"] if s["month"] == "2026-07")
        assert july["revenue_inr"] == 360000


def test_outage_marks_update_failed_and_others_continue(env):
    with client(TruthReplay(TRUTH, fail_ids={"ledgerleaf-2026-11"}))[0] as c:
        stats = c.post(f"/run?today={TODAY}").json()
        assert (stats["read"], stats["failed"]) == (32, 1)
        # LedgerLeaf's July-October revenue is already flat, so its flag stands without November
        assert stats["flags"] == 5
        assert c.get("/failed-updates").json()[0]["subject"].startswith("LedgerLeaf update - November")


def test_corrected_update_revises_metric(env):
    from app.db import session_scope
    from app.pulse import ingest

    model = TruthReplay(TRUTH)
    set_model_override(model.model)
    src = DirectorySource(UPDATES).fetch()
    msg = next(m for m in src if m.id == "solarsaathi-2026-11")
    with session_scope() as db:
        ingest(db, msg)
    fixed = dict(TRUTH)
    corrected = {**TRUTH["solarsaathi-2026-11"], "metrics": [{"name": "revenue_inr", "value": 620000, "quote": "Revenue for November was Rs 6,20,000"}]}
    model2 = TruthReplay({**fixed, "solarsaathi-2026-11": corrected})
    set_model_override(model2.model)
    resend = IncomingUpdate("resend-1", msg.sender, "SolarSaathi update - November 2026 (corrected)", msg.received_on, msg.body + "\nCorrection: Revenue for November was Rs 6,20,000.")
    with session_scope() as db:
        ingest(db, resend)
        from sqlalchemy import select

        from app.models import AuditEvent, Metric

        m = db.scalar(select(Metric).where(Metric.month == "2026-11", Metric.name == "revenue_inr"))
        assert m.value == 620000
        assert db.scalar(select(AuditEvent).where(AuditEvent.event == "metric_revised")) is not None


def test_flag_rules_individually():
    s = {"2026-09": {"revenue_inr": 100, "burn_inr": 50, "cash_inr": 1000}, "2026-10": {"revenue_inr": 101, "burn_inr": 50, "cash_inr": 950}}
    assert evaluate(s, date(2026, 11, 5), date(2026, 12, 1), RULES) == []
    s["2026-11"] = {"revenue_inr": 70, "burn_inr": 400, "cash_inr": 900}
    kinds = {f.kind for f in evaluate(s, date(2026, 12, 5), date(2026, 12, 10), RULES)}
    assert kinds == {"revenue_drop", "low_runway"}
    assert {f.kind for f in evaluate({}, date(2026, 9, 1), date(2026, 12, 10), RULES)} == {"silent"}


def test_mentor_capacity_and_threshold():
    mentors = [Mentor("a", "A", "a@x", ("fundraising",), ("climate",), "angel investor", 1), Mentor("b", "B", "b@x", ("hiring",), ("climate",), "", 2)]
    got = match("fundraising", "raise from angel investor", "climate", mentors, load={})
    assert [m.id for m, _, _ in got] == ["a"]  # B only matches sector, below threshold
    assert match("fundraising", "raise", "climate", mentors, load={"a": 1}) == []
