from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.db.session import get_db
from app.models.user import User
from app.schemas.scan import (
    ScanCreate,
    ScanListResponse,
    ScanResponse,
)
from app.services.scan_service import (
    cancel_scan,
    create_scan,
    get_scan,
    get_scans,
)

import logging
from datetime import datetime, timezone

from app.workers.tasks import process_scan

logger = logging.getLogger(__name__)

router = APIRouter(
    prefix="/scans",
    tags=["Scans"],
)


@router.post(
    "/repositories/{repository_id}",
    response_model=ScanResponse,
    status_code=status.HTTP_202_ACCEPTED,
)
def create_repository_scan(
    repository_id: int,
    payload: ScanCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    scan = create_scan(
        db=db,
        repository_id=repository_id,
        user_id=current_user.id,
        scan_type=payload.scan_type,
        branch=payload.branch,
        commit_hash=payload.commit_hash,
    )

    if scan is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Repository not found",
        )

    try:
        # create_scan() commits the scan before it is queued.
        task = process_scan.delay(scan.id)

        scan.celery_task_id = task.id
        db.commit()
        db.refresh(scan)

    except Exception:
        db.rollback()
        logger.exception(
            "Failed to enqueue scan %s",
            scan.id,
        )

        scan.status = "failed"
        scan.error_message = "Failed to enqueue scan. Check Redis and Celery Worker."
        scan.finished_at = datetime.now(timezone.utc)

        db.commit()
        db.refresh(scan)

        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Scan could not be queued",
        )

    return scan


@router.get(
    "/",
    response_model=ScanListResponse,
)
def list_scans(
    repository_id: int | None = Query(default=None, gt=0),
    scan_status: Literal[
        "queued",
        "running",
        "completed",
        "failed",
        "cancelled",
    ] | None = Query(default=None, alias="status"),
    skip: int = Query(default=0, ge=0),
    limit: int = Query(default=20, ge=1, le=100),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    scans, total = get_scans(
        db=db,
        user_id=current_user.id,
        repository_id=repository_id,
        status=scan_status,
        skip=skip,
        limit=limit,
    )

    return ScanListResponse(
        items=scans,
        total=total,
        skip=skip,
        limit=limit,
    )


@router.get(
    "/{scan_id}",
    response_model=ScanResponse,
)
def get_scan_by_id(
    scan_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    scan = get_scan(
        db=db,
        scan_id=scan_id,
        user_id=current_user.id,
    )

    if scan is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Scan not found",
        )

    return scan


@router.post(
    "/{scan_id}/cancel",
    response_model=ScanResponse,
)
def cancel_scan_by_id(
    scan_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    scan = cancel_scan(
        db=db,
        scan_id=scan_id,
        user_id=current_user.id,
    )

    if scan is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Scan not found or cannot be cancelled",
        )

    return scan
