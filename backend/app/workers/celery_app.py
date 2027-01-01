
from celery import Celery

from app.core.config import settings


celery_app = Celery(
    "sentinel",
    broker=settings.REDIS_URL,
    backend=settings.REDIS_URL,
    include=["app.workers.tasks"],
)

celery_app.conf.update(
    task_serializer="json",
    accept_content=["json"],
    result_serializer="json",

    timezone="UTC",
    enable_utc=True,

    task_track_started=True,
    task_acks_late=True,
    worker_prefetch_multiplier=1,

    # Must cover one checkout and every scanner of a full scan, and stay
    # below scan_pipeline.STALE_AFTER.
    task_soft_time_limit=900,
    task_time_limit=960,

    result_expires=3600,
)
