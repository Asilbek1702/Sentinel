"""Parser for Bandit's JSON report (``bandit -f json``)."""

import re
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict

from app.schemas.finding import FindingConfidence, FindingSeverity
from app.scanners.contracts import (
    NormalizedFinding,
    ScannerOutputError,
    ScannerParseResult,
)
from app.scanners.normalization import (
    build_fingerprint,
    collect_findings,
    load_json,
    normalize_line_number,
    normalize_path,
)
from app.scanners.redaction import (
    REDACTED,
    redact_python_line,
    redact_quoted,
)


BanditLevel = Literal["UNDEFINED", "LOW", "MEDIUM", "HIGH"]

# Bandit has no "critical" level, so none is invented here.
SEVERITY_MAP: dict[str, FindingSeverity] = {
    "HIGH": "high",
    "MEDIUM": "medium",
    "LOW": "low",
    "UNDEFINED": "info",
}

CONFIDENCE_MAP: dict[str, FindingConfidence] = {
    "HIGH": "high",
    "MEDIUM": "medium",
    "LOW": "low",
    "UNDEFINED": "low",
}

# These rules put the detected password itself into issue_text.
PASSWORD_RULE_TITLES = {
    "B105": "Possible hardcoded password in a string",
    "B106": "Possible hardcoded password in a function argument",
    "B107": "Possible hardcoded password in a function default",
}

_DOCS_URL = re.compile(
    r"https://bandit\.readthedocs\.io/[A-Za-z0-9_./#-]{1,300}"
)


class _BanditRecord(BaseModel):
    model_config = ConfigDict(strict=True, hide_input_in_errors=True)

    filename: str
    test_id: str
    issue_text: str
    issue_severity: BanditLevel
    issue_confidence: BanditLevel
    issue_cwe: dict[str, Any] = {}
    line_number: int | None = None
    col_offset: int | None = None
    code: str = ""
    more_info: str | None = None


def _snippet(code: str, line_number: int | None) -> str | None:
    """Return only the reported line, without its surrounding context."""
    for numbered_line in code.split("\n"):
        number, _, line = numbered_line.partition(" ")
        if number == str(line_number):
            return redact_python_line(line) or None
    return None


def _cwe(value: dict[str, Any]) -> str | None:
    cwe_id = value.get("id")
    if type(cwe_id) is int and 0 < cwe_id < 1_000_000:
        return f"CWE-{cwe_id}"
    return None


def parse_bandit_output(
    raw: bytes,
    source_root: str | None = None,
) -> ScannerParseResult:
    """Parse and redact a Bandit report.

    Raises ScannerOutputError if the report as a whole is unusable; invalid
    individual records are counted in the result.
    """
    report = load_json(raw)

    if (
        not isinstance(report, dict)
        or not isinstance(report.get("results"), list)
        or not isinstance(report.get("errors"), list)
    ):
        raise ScannerOutputError("Unexpected Bandit report structure")

    def normalize(data: Any) -> NormalizedFinding:
        record = _BanditRecord.model_validate(data)
        file_path = normalize_path(record.filename, source_root)
        line_number = normalize_line_number(record.line_number)

        if record.test_id in PASSWORD_RULE_TITLES:
            title = PASSWORD_RULE_TITLES[record.test_id]
            snippet = REDACTED
        else:
            title = redact_quoted(record.issue_text)
            snippet = _snippet(record.code, line_number)

        recommendation = None
        if record.more_info and _DOCS_URL.fullmatch(record.more_info):
            recommendation = f"See {record.more_info}"

        return NormalizedFinding(
            tool="bandit",
            rule_id=record.test_id,
            title=title,
            severity=SEVERITY_MAP[record.issue_severity],
            confidence=CONFIDENCE_MAP[record.issue_confidence],
            file_path=file_path,
            line_number=line_number,
            code_snippet=snippet,
            cwe=_cwe(record.issue_cwe),
            recommendation=recommendation,
            fingerprint=build_fingerprint(
                tool="bandit",
                rule_id=record.test_id,
                file_path=file_path,
                line_number=line_number,
                column=record.col_offset,
            ),
        )

    return collect_findings(
        "bandit",
        report["results"],
        normalize,
        tool_error_count=len(report["errors"]),
    )
