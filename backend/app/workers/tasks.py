
import logging
from datetime import datetime, timezone

from celery.signals import worker_ready

from app.db.session import SessionLocal
from app.scanners.staging import remove_stale_workspaces
from app.services.scan_pipeline import (
    STALE_AFTER,
    claim_scan,
    execute_scan,
    fail_stale_scans,
    finish_scan,
    get_scan_status,
)
from app.workers.celery_app import celery_app


logger = logging.getLogger(__name__)


@celery_app.task(name="sentinel.health_check")
def health_check():
    return {
        "status": "ok",
        "service": "SENTINEL Celery Worker",
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }


@celery_app.task(name="sentinel.add_numbers")
def add_numbers(a: int, b: int):
    return {
        "result": a + b,
    }


@celery_app.task(name="sentinel.clean_up_stale_scans")
def clean_up_stale_scans():
    """Recover from workers that were killed in the middle of a scan."""
    db = SessionLocal()

    try:
        failed = fail_stale_scans(db)
    finally:
        db.close()

    removed = remove_stale_workspaces(STALE_AFTER.total_seconds())

    if failed or removed:
        logger.warning(
            "Cleaned up %s stale scans and %s workspaces", failed, removed
        )

    return {"failed_scans": failed, "removed_workspaces": removed}


@worker_ready.connect
def clean_up_on_start(**_kwargs):
    try:
        clean_up_stale_scans()
    except Exception:
        logger.exception("Stale scan cleanup failed")


def schedule_clean_up():
    """Check on this scan later, in case this worker does not survive it."""
    try:
        clean_up_stale_scans.apply_async(
            countdown=STALE_AFTER.total_seconds() + 60
        )
    except Exception:
        logger.exception("Could not schedule stale scan cleanup")


@celery_app.task(name="sentinel.process_scan")
def process_scan(scan_id: int):
    db = SessionLocal()

    try:
        # Skips scans that were cancelled while queued and duplicate
        # deliveries of a scan that has already been started.
        if not claim_scan(db, scan_id):
            return {
                "scan_id": scan_id,
                "status": get_scan_status(db, scan_id) or "not_found",
            }

        logger.info("Scan %s started", scan_id)
        schedule_clean_up()

        status = execute_scan(db, scan_id)
        logger.info("Scan %s ended with status %s", scan_id, status)

        return {"scan_id": scan_id, "status": status}

    except Exception:
        db.rollback()
        logger.exception("Unexpected error while processing scan %s", scan_id)
        finish_scan(
            db,
            scan_id,
            error_message="Unexpected worker error. Check worker logs.",
        )
        raise

    finally:
        db.close()
