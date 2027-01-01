from typing import Annotated, Literal

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.db.session import get_db
from app.models.user import User
from app.schemas.finding import (
    FindingListResponse,
    FindingResponse,
    FindingSummary,
)
from app.services.finding_service import (
    get_finding,
    get_findings,
    get_user_findings,
    summarize_findings,
)


router = APIRouter(
    prefix="/findings",
    tags=["Findings"],
)


@router.get(
    "/",
    response_model=FindingListResponse,
)
def list_user_findings(
    repository_id: int | None = Query(default=None, gt=0),
    scan_id: int | None = Query(default=None, gt=0),
    severity: Literal[
        "critical",
        "high",
        "medium",
        "low",
        "info",
    ] | None = Query(default=None),
    tool: Annotated[str | None, Query(min_length=1, max_length=50)] = None,
    latest_only: bool = Query(default=False),
    sort: Literal["newest", "severity"] = Query(default="newest"),
    skip: int = Query(default=0, ge=0),
    limit: int = Query(default=50, ge=1, le=100),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    items, total = get_user_findings(
        db=db,
        user_id=current_user.id,
        repository_id=repository_id,
        scan_id=scan_id,
        severity=severity,
        tool=tool,
        latest_only=latest_only,
        sort=sort,
        skip=skip,
        limit=limit,
    )

    return FindingListResponse(
        items=items,
        total=total,
        skip=skip,
        limit=limit,
    )


@router.get(
    "/summary",
    response_model=FindingSummary,
)
def summarize_user_findings(
    repository_id: int | None = Query(default=None, gt=0),
    scan_id: int | None = Query(default=None, gt=0),
    tool: Annotated[str | None, Query(min_length=1, max_length=50)] = None,
    latest_only: bool = Query(default=False),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return summarize_findings(
        db=db,
        user_id=current_user.id,
        repository_id=repository_id,
        scan_id=scan_id,
        tool=tool,
        latest_only=latest_only,
    )


@router.get(
    "/scans/{scan_id}",
    response_model=FindingListResponse,
)
def list_scan_findings(
    scan_id: int,
    severity: Literal[
        "critical",
        "high",
        "medium",
        "low",
        "info",
    ] | None = Query(default=None),
    tool: Annotated[str | None, Query(min_length=1, max_length=50)] = None,
    skip: int = Query(default=0, ge=0),
    limit: int = Query(default=50, ge=1, le=100),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    result = get_findings(
        db=db,
        scan_id=scan_id,
        user_id=current_user.id,
        severity=severity,
        tool=tool,
        skip=skip,
        limit=limit,
    )

    if result is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Scan not found",
        )

    items, total = result

    return FindingListResponse(
        items=items,
        total=total,
        skip=skip,
        limit=limit,
    )


@router.get(
    "/{finding_id}",
    response_model=FindingResponse,
)
def get_finding_by_id(
    finding_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    finding = get_finding(
        db=db,
        finding_id=finding_id,
        user_id=current_user.id,
    )

    if finding is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Finding not found",
        )

    return finding
