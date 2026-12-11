"""Celery worker + beat schedule (optional; requires Redis).

    celery -A app.workers.celery_app worker -l info
    celery -A app.workers.celery_app beat -l info

Without Redis, set SC_ENABLE_INPROCESS_SCHEDULER=true or use the admin
"Run jobs" buttons.
"""
from __future__ import annotations

from celery import Celery
from celery.schedules import crontab

from app.core.config import get_settings

celery = Celery("startupconnect", broker=get_settings().redis_url, backend=get_settings().redis_url)
celery.conf.update(task_serializer="json", result_serializer="json", accept_content=["json"], timezone="Asia/Kolkata",
                   task_acks_late=True, worker_prefetch_multiplier=1)
celery.conf.beat_schedule = {
    "notification-cycle-hourly": {"task": "app.workers.celery_app.notification_cycle", "schedule": crontab(minute=7)},
    "collect-due-sources": {"task": "app.workers.celery_app.collect_due_sources", "schedule": crontab(minute=23,
                                                                                                     hour="*/6")},
}


@celery.task
def notification_cycle():
    from app.core.database import SessionLocal
    from app.services.notifications.service import run_cycle

    db = SessionLocal()
    try:
        return run_cycle(db)
    finally:
        db.close()


@celery.task
def collect_due_sources():
    from app.core.database import SessionLocal
    from app.services.ingestion.pipeline import due_sources, run_source

    db = SessionLocal()
    try:
        return [run_source(db, s).get("status") for s in due_sources(db)]
    finally:
        db.close()


@celery.task
def reindex():
    from app.core.database import SessionLocal
    from app.services.retrieval.indexer import reindex_all

    db = SessionLocal()
    try:
        return reindex_all(db)
    finally:
        db.close()
