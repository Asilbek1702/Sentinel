from sqlalchemy import and_, case, func, or_, select
from sqlalchemy.orm import Query, Session, contains_eager, joinedload

from app.models.finding import Finding
from app.models.repository import Repository
from app.models.scan import Scan
from app.services.scan_pipeline import TOOLS_BY_SCAN_TYPE


SEVERITIES = ("critical", "high", "medium", "low", "info")

# Scan types whose completed scans cover a tool.
_SCAN_TYPES_BY_TOOL = {
    tool: tuple(
        scan_type
        for scan_type, tools in TOOLS_BY_SCAN_TYPE.items()
        if tool in tools
    )
    for tool in {
        tool for tools in TOOLS_BY_SCAN_TYPE.values() for tool in tools
    }
}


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

    query = (
        db.query(Finding)
        .options(joinedload(Finding.scan).joinedload(Scan.repository))
        .filter(Finding.scan_id == scan_id)
    )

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


def _is_current(user_id: int):
    """Match findings of the latest completed scan per repository and tool.

    Without this, every repeated scan would count the same problem again. It
    is decided per tool because a later secrets-only scan says nothing about
    earlier Bandit findings.
    """
    return or_(
        *(
            and_(
                Finding.tool == tool,
                Finding.scan_id.in_(
                    select(func.max(Scan.id))
                    .join(Repository, Scan.repository_id == Repository.id)
                    .where(
                        Repository.user_id == user_id,
                        Scan.status == "completed",
                        Scan.scan_type.in_(scan_types),
                    )
                    .group_by(Scan.repository_id)
                ),
            )
            for tool, scan_types in sorted(_SCAN_TYPES_BY_TOOL.items())
        )
    )


def _user_findings_query(
    db: Session,
    user_id: int,
    repository_id: int | None,
    scan_id: int | None,
    severity: str | None,
    tool: str | None,
    latest_only: bool,
) -> Query:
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

    if latest_only:
        query = query.filter(_is_current(user_id))

    return query


def get_user_findings(
    db: Session,
    user_id: int,
    repository_id: int | None = None,
    scan_id: int | None = None,
    severity: str | None = None,
    tool: str | None = None,
    latest_only: bool = False,
    sort: str = "newest",
    skip: int = 0,
    limit: int = 50,
) -> tuple[list[Finding], int]:
    query = _user_findings_query(
        db, user_id, repository_id, scan_id, severity, tool, latest_only
    )

    total = query.with_entities(func.count(Finding.id)).scalar() or 0

    if sort == "severity":
        rank = case(
            {name: index for index, name in enumerate(SEVERITIES)},
            value=Finding.severity,
        )
        order = (
            rank,
            Repository.full_name,
            Finding.file_path,
            Finding.line_number,
            Finding.id,
        )
    else:
        order = (Finding.created_at.desc(), Finding.id.desc())

    items = (
        query.options(
            contains_eager(Finding.scan).contains_eager(Scan.repository)
        )
        .order_by(*order)
        .offset(skip)
        .limit(limit)
        .all()
    )

    return items, total


def summarize_findings(
    db: Session,
    user_id: int,
    repository_id: int | None = None,
    scan_id: int | None = None,
    tool: str | None = None,
    latest_only: bool = False,
) -> dict:
    """Count findings by severity and by tool."""
    rows = (
        _user_findings_query(
            db, user_id, repository_id, scan_id, None, tool, latest_only
        )
        .with_entities(Finding.severity, Finding.tool, func.count(Finding.id))
        .group_by(Finding.severity, Finding.tool)
        .all()
    )

    by_severity = dict.fromkeys(SEVERITIES, 0)
    by_tool: dict[str, int] = {}
    for severity, tool_name, count in rows:
        by_severity[severity] += count
        by_tool[tool_name] = by_tool.get(tool_name, 0) + count

    return {
        "total": sum(by_severity.values()),
        "by_severity": by_severity,
        "by_tool": by_tool,
    }
