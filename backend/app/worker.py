"""Celery worker: reads new updates every hour and recomputes flags each morning.

    celery -A app.worker.celery_app worker --beat --loglevel=info
"""

import os
from datetime import date

from celery import Celery
from celery.schedules import crontab

from app.config import get_settings
from app.db import session_scope

settings = get_settings()
celery_app = Celery("incubator_pulse", broker=settings.redis_url, backend=settings.redis_url)
celery_app.conf.update(timezone="Asia/Kolkata", task_acks_late=True, beat_schedule={"pulse-hourly": {"task": "pulse_run", "schedule": crontab(minute=15)}})


def _source():
    if os.getenv("UPDATES_SOURCE", "directory") == "gmail":
        from app.sources import GmailSource

        return GmailSource(os.getenv("GOOGLE_TOKEN_PATH", "secrets/token.json"), os.getenv("GMAIL_LABEL", "founder-updates"))
    from app.sources import DirectorySource

    return DirectorySource(settings.updates_dir)


@celery_app.task(name="pulse_run")
def pulse_run() -> dict:
    from app.pulse import run_all

    with session_scope() as db:
        return run_all(db, _source(), settings.rules_path, settings.mentors_path, date.today())
