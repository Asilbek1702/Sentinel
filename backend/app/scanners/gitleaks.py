"""Parser for the Gitleaks v8 JSON report (``--report-format json``)."""

import re
from typing import Any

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
from app.scanners.redaction import REDACTED


# Gitleaks reports neither severity nor confidence. This is SENTINEL policy.
DEFAULT_LEVELS: tuple[FindingSeverity, FindingConfidence] = ("high", "high")

RULE_LEVELS: dict[str, tuple[FindingSeverity, FindingConfidence]] = {
    # Directly usable credentials, typically with broad access.
    "aws-access-token": ("critical", "high"),
    "github-app-token": ("critical", "high"),
    "github-fine-grained-pat": ("critical", "high"),
    "github-oauth": ("critical", "high"),
    "github-pat": ("critical", "high"),
    "gitlab-pat": ("critical", "high"),
    "private-key": ("critical", "high"),
    "stripe-access-token": ("critical", "high"),
    # Keyword and entropy heuristic that is prone to false positives.
    "generic-api-key": ("medium", "low"),
}

RECOMMENDATION = (
    "Revoke and rotate the credential, then remove it from the source and "
    "from the Git history."
)

# Shorter values would mangle unrelated text when replaced.
_MIN_REPLACED_SECRET_LENGTH = 4

_COMMIT = re.compile(r"(?:[0-9a-f]{40}|[0-9a-f]{64})")


class _GitleaksRecord(BaseModel):
    """Only the fields SENTINEL needs.

    Match, Fragment, Message, Author and Email are deliberately not read.
    """

    model_config = ConfigDict(strict=True, hide_input_in_errors=True)

    RuleID: str
    Description: str = ""
    StartLine: int | None = None
    StartColumn: int | None = None
    Secret: str = ""
    File: str
    Commit: str = ""


def parse_gitleaks_output(
    raw: bytes,
    source_root: str | None = None,
) -> ScannerParseResult:
    """Parse a Gitleaks report, discarding every detected value.

    Raises ScannerOutputError if the report as a whole is unusable; invalid
    individual records are counted in the result.
    """
    report = load_json(raw)

    if not isinstance(report, list):
        raise ScannerOutputError("Unexpected Gitleaks report structure")

    def normalize(data: Any) -> NormalizedFinding:
        record = _GitleaksRecord.model_validate(data)
        file_path = normalize_path(record.File, source_root)
        description = record.Description

        if len(record.Secret) >= _MIN_REPLACED_SECRET_LENGTH:
            file_path = file_path.replace(record.Secret, REDACTED)
            description = description.replace(record.Secret, REDACTED)

        line_number = normalize_line_number(record.StartLine)
        severity, confidence = RULE_LEVELS.get(record.RuleID, DEFAULT_LEVELS)
        commit = record.Commit if _COMMIT.fullmatch(record.Commit) else None

        return NormalizedFinding(
            tool="gitleaks",
            rule_id=record.RuleID,
            title=f"Possible secret detected ({record.RuleID})",
            description=description or None,
            severity=severity,
            confidence=confidence,
            file_path=file_path,
            line_number=line_number,
            code_snippet=REDACTED,
            cwe="CWE-798",
            recommendation=RECOMMENDATION,
            fingerprint=build_fingerprint(
                tool="gitleaks",
                rule_id=record.RuleID,
                file_path=file_path,
                line_number=line_number,
                column=record.StartColumn,
                commit=commit,
            ),
        )

    return collect_findings("gitleaks", report, normalize)
