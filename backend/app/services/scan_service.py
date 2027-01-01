
from datetime import datetime, timezone

from sqlalchemy import func, select, update
from sqlalchemy.orm import Session, contains_eager

from app.models.repository import Repository
from app.models.scan import Scan


def get_user_repository(
    db: Session,
    repository_id: int,
    user_id: int,
) -> Repository | None:
    statement = select(Repository).where(
        Repository.id == repository_id,
        Repository.user_id == user_id,
    )

    return db.scalar(statement)


def create_scan(
    db: Session,
    repository_id: int,
    user_id: int,
    scan_type: str,
    branch: str | None = None,
    commit_hash: str | None = None,
) -> Scan | None:
    repository = get_user_repository(
        db=db,
        repository_id=repository_id,
        user_id=user_id,
    )

    if repository is None:
        return None

    scan = Scan(
        repository_id=repository.id,
        scan_type=scan_type,
        branch=branch or repository.default_branch,
        commit_hash=commit_hash,
        status="queued",
    )

    db.add(scan)
    db.commit()
    db.refresh(scan)

    return scan


def get_scan(
    db: Session,
    scan_id: int,
    user_id: int,
) -> Scan | None:
    statement = (
        select(Scan)
        .join(Repository)
        .where(
            Scan.id == scan_id,
            Repository.user_id == user_id,
        )
    )

    return db.scalar(statement)


def get_scans(
    db: Session,
    user_id: int,
    repository_id: int | None = None,
    status: str | None = None,
    skip: int = 0,
    limit: int = 20,
) -> tuple[list[Scan], int]:
    conditions = [Repository.user_id == user_id]

    if repository_id is not None:
        conditions.append(Scan.repository_id == repository_id)

    if status is not None:
        conditions.append(Scan.status == status)

    statement = (
        select(Scan)
        .join(Repository)
        .options(contains_eager(Scan.repository))
        .where(*conditions)
        .order_by(Scan.created_at.desc(), Scan.id.desc())
        .offset(skip)
        .limit(limit)
    )

    count_statement = (
        select(func.count(Scan.id))
        .join(Repository)
        .where(*conditions)
    )

    scans = list(db.scalars(statement).all())
    total = db.scalar(count_statement) or 0

    return scans, total


def cancel_scan(
    db: Session,
    scan_id: int,
    user_id: int,
) -> Scan | None:
    scan = get_scan(
        db=db,
        scan_id=scan_id,
        user_id=user_id,
    )

    if scan is None:
        return None

    # Conditional, so a scan that has just finished is not overwritten. The
    # worker notices the new status and stops the scanner container.
    result = db.execute(
        update(Scan)
        .where(Scan.id == scan.id, Scan.status.in_(("queued", "running")))
        .values(status="cancelled", finished_at=datetime.now(timezone.utc))
    )
    db.commit()

    if result.rowcount != 1:
        return None

    db.refresh(scan)

    return scan
