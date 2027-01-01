from sqlalchemy import func
from sqlalchemy.orm import Session

from app.models.finding import Finding
from app.models.repository import Repository
from app.models.scan import Scan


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
) -> tuple[list[Finding], int] | None:
    # None means the scan does not exist or is not owned by this user.
    if get_scan_for_user(db, scan_id, user_id) is None:
        return None

    query = db.query(Finding).filter(Finding.scan_id == scan_id)

    if severity is not None:
        query = query.filter(Finding.severity == severity)

    if tool is not None:
        query = query.filter(Finding.tool == tool)

    total = query.with_entities(func.count(Finding.id)).scalar() or 0

    items = (
        query.order_by(Finding.created_at.desc(), Finding.id.desc())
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



def get_user_findings(
    db: Session,
    user_id: int,
    repository_id: int | None = None,
    scan_id: int | None = None,
    severity: str | None = None,
    tool: str | None = None,
    skip: int = 0,
    limit: int = 50,
) -> tuple[list[Finding], int]:
    query = (
        db.query(Finding)
        .join(Scan, Finding.scan_id == Scan.id)
        .join(Repository, Scan.repository_id == Repository.id)
        .filter(Repository.user_id == user_id)
    )

    if repository_id is not None:
        query = query.filter(Scan.repository_id == repository_id)

    if scan_id is not None:
        query = query.filter(Finding.scan_id == scan_id)

    if severity is not None:
        query = query.filter(Finding.severity == severity)

    if tool is not None:
        query = query.filter(Finding.tool == tool)

    total = query.with_entities(func.count(Finding.id)).scalar() or 0

    items = (
        query.order_by(Finding.created_at.desc(), Finding.id.desc())
        .offset(skip)
        .limit(limit)
        .all()
    )

    return items, total
