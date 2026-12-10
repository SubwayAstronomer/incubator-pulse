"""HTTP API for the programme team's dashboard."""

import json
from contextlib import asynccontextmanager
from datetime import date

from fastapi import Depends, FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app import pulse
from app.config import REPO_ROOT, get_settings
from app.db import get_db
from app.matching import load_mentors
from app.models import Ask, AuditEvent, Company, Flag, Intro, Update
from app.sources import DirectorySource

settings = get_settings()


@asynccontextmanager
async def lifespan(_app):
    seed_companies()
    yield


app = FastAPI(title="incubator-pulse", version="0.1.0", lifespan=lifespan)
app.add_middleware(CORSMiddleware, allow_origins=list(settings.cors_origins), allow_methods=["*"], allow_headers=["*"])
app.state.source_factory = lambda: DirectorySource(settings.updates_dir)


class DecisionIn(BaseModel):
    reviewer: str = Field(min_length=1)
    note: str = ""


def _growth(series: dict, name: str):
    pts = sorted((m, v[name]) for m, v in series.items() if name in v)
    if len(pts) < 2 or not pts[-2][1]:
        return None
    return round((pts[-1][1] - pts[-2][1]) / pts[-2][1] * 100, 1)


def seed_companies():
    """Loads data/companies.json (name, sector, founder email) so sectors are known before the first update."""
    from app.db import session_scope

    path = REPO_ROOT / "data" / "companies.json"
    if not path.exists():
        return
    with session_scope() as db:
        for c in json.loads(path.read_text(encoding="utf-8")):
            if db.scalar(select(Company).where(Company.name == c["name"])) is None:
                db.add(Company(name=c["name"], sector=c["sector"], founder_email=c["founder_email"]))


@app.get("/health")
def health():
    return {"ok": True, "model": settings.llm_model}


@app.post("/run")
def run(today: date | None = None, db: Session = Depends(get_db)):
    return pulse.run_all(db, app.state.source_factory(), settings.rules_path, settings.mentors_path, today or date.today())


@app.get("/portfolio")
def portfolio(db: Session = Depends(get_db)):
    flags_by = {}
    for f in db.scalars(select(Flag)):
        flags_by.setdefault(f.company_id, []).append({"kind": f.kind, "severity": f.severity, "detail": f.detail})
    rows = []
    for c in db.scalars(select(Company).order_by(Company.name)):
        s = pulse.series_for(db, c.id)
        latest = max(s) if s else None
        cur = s.get(latest, {}) if latest else {}
        burns = [v["burn_inr"] for _, v in sorted(s.items()) if "burn_inr" in v][-3:]
        runway = round(cur["cash_inr"] / (sum(burns) / len(burns)), 1) if "cash_inr" in cur and burns and sum(burns) else None
        open_asks = len(list(db.scalars(select(Ask).where(Ask.company_id == c.id, Ask.status == "open"))))
        fl = flags_by.get(c.id, [])
        rows.append({"id": c.id, "name": c.name, "sector": c.sector, "latest_month": latest, "revenue_inr": cur.get("revenue_inr"), "revenue_growth_pct": _growth(s, "revenue_inr"), "burn_inr": cur.get("burn_inr"), "runway_months": runway, "headcount": cur.get("headcount"), "flags": fl, "open_asks": open_asks})
    rows.sort(key=lambda r: (-sum(2 if f["severity"] == "high" else 1 for f in r["flags"]), r["name"]))
    return rows


@app.get("/companies/{company_id}")
def company(company_id: int, db: Session = Depends(get_db)):
    c = db.get(Company, company_id)
    if c is None:
        raise HTTPException(404)
    mentors = {m.id: m for m in load_mentors(settings.mentors_path)}
    s = pulse.series_for(db, c.id)
    from app.models import Metric

    quotes = {(m.month, m.name): m.quote for m in db.scalars(select(Metric).where(Metric.company_id == c.id))}
    asks = []
    for a in db.scalars(select(Ask).where(Ask.company_id == c.id)):
        intros = [{"id": i.id, "mentor": mentors[i.mentor_id].name if i.mentor_id in mentors else i.mentor_id, "score": i.score, "why": i.why, "status": i.status} for i in db.scalars(select(Intro).where(Intro.ask_id == a.id))]
        asks.append({"id": a.id, "category": a.category, "text": a.text, "quote": a.quote, "status": a.status, "intros": intros})
    return {
        "id": c.id, "name": c.name, "sector": c.sector, "founder_email": c.founder_email,
        "series": [{"month": m, **v} for m, v in sorted(s.items())],
        "quotes": {f"{m}|{n}": q for (m, n), q in quotes.items()},
        "flags": [{"kind": f.kind, "severity": f.severity, "detail": f.detail} for f in db.scalars(select(Flag).where(Flag.company_id == c.id))],
        "asks": asks,
        "updates": [{"id": u.id, "month": u.month, "received_on": str(u.received_on), "subject": u.subject, "highlights": u.highlights, "status": u.status, "error": u.error} for u in db.scalars(select(Update).where(Update.company_id == c.id).order_by(Update.received_on.desc()))],
    }


@app.get("/intros")
def intros(status: str = "suggested", db: Session = Depends(get_db)):
    mentors = {m.id: m for m in load_mentors(settings.mentors_path)}
    out = []
    for i in db.scalars(select(Intro).where(Intro.status == status) if status != "all" else select(Intro)):
        a, c = db.get(Ask, i.ask_id), db.get(Company, i.company_id)
        m = mentors.get(i.mentor_id)
        out.append({"id": i.id, "company": c.name, "company_id": c.id, "ask": a.text, "category": a.category, "mentor": m.name if m else i.mentor_id, "mentor_note": m.note if m else "", "score": i.score, "why": i.why, "status": i.status})
    return out


@app.post("/intros/{intro_id}/{verb}")
def decide(intro_id: int, verb: str, body: DecisionIn, db: Session = Depends(get_db)):
    if verb not in ("approve", "decline"):
        raise HTTPException(404)
    intro = db.get(Intro, intro_id)
    if intro is None:
        raise HTTPException(404)
    try:
        return pulse.decide_intro(db, intro, verb == "approve", body.reviewer, body.note, settings.mentors_path)
    except ValueError as exc:
        raise HTTPException(409, str(exc))


@app.get("/failed-updates")
def failed(db: Session = Depends(get_db)):
    return [{"id": u.id, "subject": u.subject, "error": u.error} for u in db.scalars(select(Update).where(Update.status == "failed"))]


@app.get("/audit")
def audit(limit: int = 200, db: Session = Depends(get_db)):
    rows = db.scalars(select(AuditEvent).order_by(AuditEvent.id.desc()).limit(min(limit, 1000)))
    return [{"actor": e.actor, "event": e.event, "detail": {k: v for k, v in e.detail.items() if k != "trace"}, "created_at": e.created_at.isoformat()} for e in rows]
