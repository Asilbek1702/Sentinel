"""Executes a queued scan and records its outcome.

Every status change is a conditional update, so a duplicate delivery, a
cancellation and an expired run can never overwrite one another.
"""

import logging
from collections.abc import Callable
from contextlib import AbstractContextManager
from datetime import datetime, timedelta, timezone

from sqlalchemy import select, update
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app.core.config import settings
from app.models.finding import Finding
from app.models.repository import Repository
from app.models.scan import Scan
from app.scanners.checkout import CheckoutError, checked_out_repository
from app.scanners.contracts import (
    ScannerOutputError,
    ScannerParseResult,
    ScannerTool,
)
from app.scanners.engine import run_scanner
from app.scanners.sandbox import (
    ScannerCancelledError,
    ScannerExecutionError,
)
from app.scanners.staging import StagedSource, StagingError, staged_source


logger = logging.getLogger(__name__)

# Longer than any legitimate run, including workers without task time limits.
STALE_AFTER = timedelta(minutes=30)

TOOLS_BY_SCAN_TYPE: dict[str, tuple[ScannerTool, ...]] = {
    "full": ("bandit", "gitleaks"),
    "sast": ("bandit",),
    "secrets": ("gitleaks",),
}

SCAN_TYPE_UNSUPPORTED = (
    "This scan type is not supported yet. No analysis was performed."
)
FIXTURE_WARNING = (
    "The configured test directory was scanned instead of this repository."
)


def claim_scan(db: Session, scan_id: int) -> bool:
    """Move a scan from queued to running; only one caller can succeed."""
    result = db.execute(
        update(Scan)
        .where(Scan.id == scan_id, Scan.status == "queued")
        .values(status="running", started_at=datetime.now(timezone.utc))
    )
    db.commit()
    return result.rowcount == 1


def get_scan_status(db: Session, scan_id: int) -> str | None:
    status = db.scalar(select(Scan.status).where(Scan.id == scan_id))
    # Do not keep a transaction open while a scanner is running.
    db.rollback()
    return status


def finish_scan(
    db: Session,
    scan_id: int,
    *,
    error_message: str | None = None,
    warning_message: str | None = None,
    commit_hash: str | None = None,
    results: list[ScannerParseResult] | None = None,
) -> bool:
    """Store findings and the final status in one transaction.

    Returns False, storing nothing, if the scan is no longer running.
    """
    updated = db.execute(
        update(Scan)
        .where(Scan.id == scan_id, Scan.status == "running")
        .values(
            status="failed" if error_message else "completed",
            error_message=error_message,
            warning_message=warning_message,
            finished_at=datetime.now(timezone.utc),
            # Records what was analyzed when only a branch was requested.
            commit_hash=commit_hash or Scan.commit_hash,
        )
    )

    if updated.rowcount != 1:
        db.rollback()
        return False

    rows = [
        {"scan_id": scan_id, **finding.model_dump()}
        for result in results or []
        for finding in result.findings
    ]
    if rows:
        db.execute(
            insert(Finding).on_conflict_do_nothing(
                constraint="uq_findings_scan_fingerprint"
            ),
            rows,
        )

    db.commit()
    return True


def fail_stale_scans(db: Session) -> int:
    """Fail scans whose worker disappeared without recording a result."""
    now = datetime.now(timezone.utc)
    result = db.execute(
        update(Scan)
        .where(
            Scan.status == "running",
            Scan.started_at < now - STALE_AFTER,
        )
        .values(
            status="failed",
            error_message="The scan was interrupted. Start a new scan.",
            finished_at=now,
        )
    )
    db.commit()
    return result.rowcount


def _describe_gaps(
    staged: StagedSource,
    results: list[ScannerParseResult],
) -> list[str]:
    """Explain, using counts only, what the scan did not cover."""
    counts = [
        (staged.skipped_submodules, "submodules skipped"),
        (staged.skipped_links, "links skipped"),
        (staged.skipped_special, "special files skipped"),
        (staged.skipped_large, "oversized files skipped"),
        (staged.skipped_unreadable, "unreadable entries skipped"),
    ]
    for result in results:
        counts += [
            (
                result.tool_error_count,
                f"files {result.tool} could not analyze",
            ),
            (
                result.rejected_count,
                f"invalid {result.tool} records dropped",
            ),
        ]

    gaps = [f"{label}: {count}" for count, label in counts if count]
    gaps += [
        f"{result.tool} findings exceeded the limit and were cut"
        for result in results
        if result.truncated
    ]
    return gaps


def _open_source(
    db: Session,
    scan_id: int,
    is_cancelled: Callable[[], bool],
) -> AbstractContextManager[StagedSource]:
    if settings.SCANNER_FIXTURE_DIR is not None:
        return staged_source(settings.SCANNER_FIXTURE_DIR)

    row = db.execute(
        select(Repository.url, Scan.branch, Scan.commit_hash)
        .join(Scan, Scan.repository_id == Repository.id)
        .where(Scan.id == scan_id)
    ).one_or_none()
    db.rollback()

    if row is None:
        raise ScannerCancelledError("Scan no longer exists")

    return checked_out_repository(
        row.url, row.branch, row.commit_hash, is_cancelled
    )


def _scan_source(
    db: Session,
    scan_id: int,
    tools: tuple[ScannerTool, ...],
) -> bool:
    def is_cancelled() -> bool:
        return get_scan_status(db, scan_id) != "running"

    results: list[ScannerParseResult] = []
    failures: list[str] = []

    with _open_source(db, scan_id, is_cancelled) as staged:
        for tool in tools:
            if is_cancelled():
                raise ScannerCancelledError("Scan is no longer running")
            try:
                results.append(run_scanner(tool, staged, is_cancelled))
            except ScannerCancelledError:
                raise
            except (ScannerExecutionError, ScannerOutputError) as error:
                # These messages are fixed strings without scanner output.
                logger.warning(
                    "Scan %s: %s failed: %s", scan_id, tool, error
                )
                failures.append(f"{tool}: {error}")

    warnings = []
    if settings.SCANNER_FIXTURE_DIR is not None:
        warnings.append(FIXTURE_WARNING)
    if gaps := _describe_gaps(staged, results):
        warnings.append(f"Incomplete scan ({'; '.join(gaps)}).")

    # A scan with a failed tool must not look clean, but the findings of the
    # tools that did succeed are still useful.
    return finish_scan(
        db,
        scan_id,
        error_message=(
            f"Scanner failure ({'; '.join(failures)})." if failures else None
        ),
        warning_message=" ".join(warnings) or None,
        commit_hash=staged.commit,
        results=results,
    )


def execute_scan(db: Session, scan_id: int) -> str:
    """Run a claimed scan and return its final status."""
    scan_type = db.scalar(select(Scan.scan_type).where(Scan.id == scan_id))
    db.rollback()

    tools = TOOLS_BY_SCAN_TYPE.get(scan_type)

    try:
        if tools is None:
            finish_scan(db, scan_id, error_message=SCAN_TYPE_UNSUPPORTED)
        else:
            _scan_source(db, scan_id, tools)
    except ScannerCancelledError:
        logger.info("Scan %s stopped: it is no longer running", scan_id)
    except (StagingError, CheckoutError, ScannerExecutionError) as error:
        # Tool failures are handled per tool, so this is about the source.
        # All of these messages are fixed strings.
        finish_scan(
            db,
            scan_id,
            error_message=f"Source could not be prepared: {error}.",
        )

    return get_scan_status(db, scan_id) or "not_found"
