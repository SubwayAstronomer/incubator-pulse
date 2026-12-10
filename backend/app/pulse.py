"""Ingests founder updates, keeps the metric time series, raises flags and suggests mentor intros."""

import traceback
from collections import defaultdict
from datetime import date

from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session

from app import agent
from app.flags import evaluate, load_rules
from app.matching import load_mentors, match
from app.models import Ask, AuditEvent, Company, Flag, Intro, Metric, Update
from app.sources import IncomingUpdate


def audit(db: Session, actor: str, event: str, **detail) -> None:
    db.add(AuditEvent(actor=actor, event=event, detail=detail))


def history(db: Session) -> dict:
    out: dict = defaultdict(lambda: defaultdict(dict))
    for m, name in db.execute(select(Metric, Company.name).join(Company, Company.id == Metric.company_id)):
        out[name.lower()][m.month][m.name] = m.value
    return {k: dict(v) for k, v in out.items()}


def series_for(db: Session, company_id: int) -> dict:
    s: dict = defaultdict(dict)
    for m in db.scalars(select(Metric).where(Metric.company_id == company_id)):
        s[m.month][m.name] = m.value
    return dict(s)


def _company_for(db: Session, name: str, sender: str) -> Company:
    email = sender.split("<")[-1].strip(">").strip().lower()
    c = db.scalar(select(Company).where(func.lower(Company.founder_email) == email)) if email else None
    c = c or db.scalar(select(Company).where(func.lower(Company.name) == name.strip().lower()))
    if c is None:
        c = Company(name=name.strip(), founder_email=email)
        db.add(c)
        db.flush()
        audit(db, "agent:update_reader", "company_created", company=c.name)
    return c


def ingest(db: Session, msg: IncomingUpdate) -> Update | None:
    if db.scalar(select(Update).where(Update.source_id == msg.id)) is not None:
        return None
    up = Update(source_id=msg.id, received_on=msg.received_on, sender=msg.sender, subject=msg.subject, text=msg.body[:20000])
    db.add(up)
    db.commit()
    try:
        reading = agent.read_update(up.text, f"From: {msg.sender}\nSubject: {msg.subject}\nSent: {msg.received_on}", history(db))
    except Exception as exc:
        db.rollback()
        up.status, up.error = "failed", f"{type(exc).__name__}: {exc}"
        audit(db, "agent:update_reader", "update_failed", update=up.id, error=up.error, trace=traceback.format_exc()[-1200:])
        db.commit()
        return up

    company = _company_for(db, reading.company_name, msg.sender)
    up.company_id, up.month, up.highlights, up.status = company.id, reading.month, reading.highlights[:3], "read"
    for mv in reading.metrics:
        existing = db.scalar(select(Metric).where(Metric.company_id == company.id, Metric.month == reading.month, Metric.name == mv.name))
        if existing:
            if existing.value != mv.value:
                audit(db, "agent:update_reader", "metric_revised", company=company.name, month=reading.month, metric=mv.name, old=existing.value, new=mv.value)
            existing.value, existing.quote, existing.update_id = mv.value, mv.quote, up.id
        else:
            db.add(Metric(company_id=company.id, update_id=up.id, month=reading.month, name=mv.name, value=mv.value, quote=mv.quote))
    for a in reading.asks:
        db.add(Ask(company_id=company.id, update_id=up.id, category=a.category, text=a.text, quote=a.quote))
    audit(db, "agent:update_reader", "update_read", update=up.id, company=company.name, month=reading.month, metrics=len(reading.metrics), asks=len(reading.asks))
    db.commit()
    return up


def recompute_flags(db: Session, rules_path, today: date) -> int:
    rules = load_rules(rules_path)
    db.execute(delete(Flag))
    n = 0
    for c in db.scalars(select(Company)):
        last = db.scalar(select(func.max(Update.received_on)).where(Update.company_id == c.id, Update.status == "read"))
        for f in evaluate(series_for(db, c.id), last, today, rules):
            db.add(Flag(company_id=c.id, kind=f.kind, severity=f.severity, detail=f.detail, as_of=today))
            n += 1
    audit(db, "system", "flags_recomputed", today=str(today), flags=n)
    db.commit()
    return n


def suggest_intros(db: Session, mentors_path, today: date) -> int:
    mentors = load_mentors(mentors_path)
    month_start = today.replace(day=1)
    load: dict = defaultdict(int)
    for i in db.scalars(select(Intro).where(Intro.status == "approved")):
        if i.created_at.date() >= month_start:
            load[i.mentor_id] += 1
    n = 0
    for ask in db.scalars(select(Ask).where(Ask.status == "open")):
        if db.scalar(select(Intro).where(Intro.ask_id == ask.id)) is not None:
            continue
        company = db.get(Company, ask.company_id)
        for mentor, score, why in match(ask.category, ask.text, company.sector, mentors, load):
            db.add(Intro(ask_id=ask.id, company_id=company.id, mentor_id=mentor.id, score=score, why=why))
            n += 1
    audit(db, "system", "intros_suggested", count=n)
    db.commit()
    return n


def intro_email(company: Company, ask: Ask, mentor) -> dict:
    return {
        "to": f"{mentor.email}, {company.founder_email}",
        "subject": f"Intro: {company.name} <> {mentor.name}",
        "body": f"Hi {mentor.name.split()[0]},\n\nMeet the founders of {company.name}. In their latest update they asked for: \"{ask.quote}\".\n"
        f"Given your background ({mentor.note}), a 30-minute call would help them a lot.\n\nI'll let you two take it from here.",
    }


def decide_intro(db: Session, intro: Intro, approve: bool, reviewer: str, note: str, mentors_path) -> dict:
    if intro.status != "suggested":
        raise ValueError(f"intro is already {intro.status}")
    intro.status, intro.decided_by, intro.note = ("approved" if approve else "declined"), reviewer, note
    ask = db.get(Ask, intro.ask_id)
    draft = None
    if approve:
        ask.status = "matched"
        mentor = next(m for m in load_mentors(mentors_path) if m.id == intro.mentor_id)
        draft = intro_email(db.get(Company, intro.company_id), ask, mentor)
    audit(db, f"person:{reviewer}", "intro_approved" if approve else "intro_declined", intro=intro.id, mentor=intro.mentor_id, note=note)
    db.commit()
    return {"id": intro.id, "status": intro.status, "email_draft": draft}


def run_all(db: Session, source, rules_path, mentors_path, today: date) -> dict:
    stats = {"read": 0, "failed": 0}
    for msg in source.fetch():
        up = ingest(db, msg)
        if up is not None:
            stats["read" if up.status == "read" else "failed"] += 1
    stats["flags"] = recompute_flags(db, rules_path, today)
    stats["intros"] = suggest_intros(db, mentors_path, today)
    return stats
