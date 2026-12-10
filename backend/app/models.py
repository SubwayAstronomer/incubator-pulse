"""Tables: portfolio companies, the updates they send, metrics per month, flags, asks and intros."""

from datetime import date, datetime, timezone

from sqlalchemy import JSON, Date, DateTime, Float, ForeignKey, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db import Base


def utcnow():
    return datetime.now(timezone.utc)


class Company(Base):
    __tablename__ = "companies"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String(200), unique=True)
    sector: Mapped[str] = mapped_column(String(50), default="other")
    founder_email: Mapped[str] = mapped_column(String(200), default="")
    updates: Mapped[list["Update"]] = relationship(back_populates="company", order_by="Update.month")


class Update(Base):
    __tablename__ = "updates"
    __table_args__ = (UniqueConstraint("source_id", name="uq_update_source"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    source_id: Mapped[str] = mapped_column(String(200))
    company_id: Mapped[int | None] = mapped_column(ForeignKey("companies.id"), nullable=True)
    month: Mapped[str | None] = mapped_column(String(7), nullable=True)  # YYYY-MM the update reports on
    received_on: Mapped[date] = mapped_column(Date)
    sender: Mapped[str] = mapped_column(String(200), default="")
    subject: Mapped[str] = mapped_column(String(300), default="")
    text: Mapped[str] = mapped_column(Text)
    highlights: Mapped[list] = mapped_column(JSON, default=list)
    status: Mapped[str] = mapped_column(String(20), default="new")  # new | read | failed
    error: Mapped[str | None] = mapped_column(Text, nullable=True)
    company: Mapped[Company | None] = relationship(back_populates="updates")


class Metric(Base):
    __tablename__ = "metrics"
    __table_args__ = (UniqueConstraint("company_id", "month", "name", name="uq_metric"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    company_id: Mapped[int] = mapped_column(ForeignKey("companies.id"), index=True)
    update_id: Mapped[int] = mapped_column(ForeignKey("updates.id"))
    month: Mapped[str] = mapped_column(String(7))
    name: Mapped[str] = mapped_column(String(30))  # revenue_inr | burn_inr | cash_inr | headcount | customers
    value: Mapped[float] = mapped_column(Float)
    quote: Mapped[str] = mapped_column(Text, default="")


class Ask(Base):
    __tablename__ = "asks"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    company_id: Mapped[int] = mapped_column(ForeignKey("companies.id"), index=True)
    update_id: Mapped[int] = mapped_column(ForeignKey("updates.id"))
    category: Mapped[str] = mapped_column(String(30))
    text: Mapped[str] = mapped_column(Text)
    quote: Mapped[str] = mapped_column(Text)
    status: Mapped[str] = mapped_column(String(20), default="open")  # open | matched | closed


class Flag(Base):
    __tablename__ = "flags"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    company_id: Mapped[int] = mapped_column(ForeignKey("companies.id"), index=True)
    kind: Mapped[str] = mapped_column(String(30))  # low_runway | revenue_drop | revenue_flat | burn_outpacing | silent
    severity: Mapped[str] = mapped_column(String(10))  # high | medium
    detail: Mapped[str] = mapped_column(Text)
    as_of: Mapped[date] = mapped_column(Date)


class Intro(Base):
    """A suggested mentor introduction. Nothing is sent until a programme manager approves."""

    __tablename__ = "intros"
    __table_args__ = (UniqueConstraint("ask_id", "mentor_id", name="uq_intro"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    ask_id: Mapped[int] = mapped_column(ForeignKey("asks.id"))
    company_id: Mapped[int] = mapped_column(ForeignKey("companies.id"))
    mentor_id: Mapped[str] = mapped_column(String(20))
    score: Mapped[float] = mapped_column(Float)
    why: Mapped[str] = mapped_column(Text)
    status: Mapped[str] = mapped_column(String(20), default="suggested")  # suggested | approved | declined
    decided_by: Mapped[str | None] = mapped_column(String(100), nullable=True)
    note: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class AuditEvent(Base):
    __tablename__ = "audit_events"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    actor: Mapped[str] = mapped_column(String(100))
    event: Mapped[str] = mapped_column(String(60))
    detail: Mapped[dict] = mapped_column(JSON, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
