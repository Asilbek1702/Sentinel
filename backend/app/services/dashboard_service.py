from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models.repository import Repository
from app.models.scan import Scan
from app.services.finding_service import summarize_findings


def get_dashboard(db: Session, user_id: int) -> dict:
    repositories = db.scalar(
        select(func.count(Repository.id)).where(Repository.user_id == user_id)
    )
    scans, active_scans = db.execute(
        select(
            func.count(Scan.id),
            func.count(Scan.id).filter(
                Scan.status.in_(("queued", "running"))
            ),
        )
        .join(Repository)
        .where(Repository.user_id == user_id)
    ).one()

    return {
        "repositories": repositories or 0,
        "scans": scans,
        "active_scans": active_scans,
        "findings": summarize_findings(
            db=db, user_id=user_id, latest_only=True
        ),
    }
