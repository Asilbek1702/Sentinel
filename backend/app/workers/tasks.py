
import logging
from datetime import datetime, timezone

from app.db.session import SessionLocal
from app.models.scan import Scan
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


@celery_app.task(
    bind=True,
    name="sentinel.process_scan",
)
def process_scan(self, scan_id: int):
    db = SessionLocal()

    try:
        scan = db.get(Scan, scan_id)

        if scan is None:
            logger.warning("Scan %s not found", scan_id)
            return {
                "scan_id": scan_id,
                "status": "not_found",
            }

        # Do not start a scan that was cancelled while queued.
        if scan.status != "queued":
            return {
                "scan_id": scan_id,
                "status": scan.status,
            }

        scan.status = "running"
        scan.started_at = datetime.now(timezone.utc)
        db.commit()

        logger.info("Scan %s started", scan_id)

        # Scanner execution will be implemented in a later stage.
        scan.status = "failed"
        scan.error_message = (
            "Scanner pipeline is not configured yet. "
            "No repository analysis was performed."
        )
        scan.finished_at = datetime.now(timezone.utc)
        db.commit()

        logger.info("Scan %s stopped: scanner pipeline is not configured", scan_id)

        return {
            "scan_id": scan_id,
            "status": "failed",
            "reason": "scanner_pipeline_not_configured",
        }

    except Exception:
        db.rollback()
        logger.exception("Unexpected error while processing scan %s", scan_id)

        scan = db.get(Scan, scan_id)

        if scan is not None and scan.status in ("queued", "running"):
            scan.status = "failed"
            scan.error_message = "Unexpected worker error. Check worker logs."
            scan.finished_at = datetime.now(timezone.utc)
            db.commit()

        raise

    finally:
        db.close()
