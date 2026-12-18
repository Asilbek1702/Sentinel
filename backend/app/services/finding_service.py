from sqlalchemy import func
from sqlalchemy.orm import Session

from app.models.finding import Finding
from app.models.scan import Scan
from app.models.repository import Repository


def get_scan_for_user(
    db: Session,
    scan_id: int,
    user_id: int,
) -> Scan | None:
    return (
        db.query(Scan)
        .join(Repository, Scan.repository_id == Repository.id)
        .filter(
            Scan.id == scan_id,
            Repository.user_id == user_id,
        )
        .first()
    )


def get_findings(
    db: Session,
    scan_id: int,
    user_id: int,
    severity: str | None = None,
    tool: str | None = None,
    skip: int = 0,
    limit: int = 50,
) -> tuple[list[Finding], int]:
    scan = get_scan_for_user(db, scan_id, user_id)

    if scan is None:
        return [], 0

    query = db.query(Finding).filter(
        Finding.scan_id == scan_id,
    )

    if severity:
        query = query.filter(Finding.severity == severity)

    if tool:
        query = query.filter(Finding.tool == tool)

    total = query.with_entities(
        func.count(Finding.id)
    ).scalar() or 0

    items = (
        query.order_by(
            Finding.created_at.desc(),
            Finding.id.desc(),
        )
        .offset(skip)
        .limit(limit)
        .all()
    )

    return items, total


def get_finding(
    db: Session,
    finding_id: int,
    user_id: int,
) -> Finding | None:
    return (
        db.query(Finding)
        .join(Scan, Finding.scan_id == Scan.id)
        .join(Repository, Scan.repository_id == Repository.id)
        .filter(
            Finding.id == finding_id,
            Repository.user_id == user_id,
        )
        .first()
    )