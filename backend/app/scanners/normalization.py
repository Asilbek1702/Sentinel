"""Helpers shared by scanner parsers."""

import hashlib
import json
import re
from collections.abc import Callable
from typing import Any

from app.scanners.contracts import (
    MAX_FINDINGS,
    MAX_LINE_NUMBER,
    MAX_OUTPUT_BYTES,
    NormalizedFinding,
    ScannerOutputError,
    ScannerParseResult,
    ScannerRecordError,
    ScannerTool,
    replace_unsafe_path_characters,
)
from app.scanners.redaction import redact_known_tokens


FINGERPRINT_VERSION = "v1"


def load_json(raw: bytes) -> Any:
    """Decode bounded scanner output without leaking it through errors."""
    if len(raw) > MAX_OUTPUT_BYTES:
        raise ScannerOutputError("Scanner output exceeds the size limit")

    try:
        return json.loads(raw.decode("utf-8"))
    except (ValueError, RecursionError):
        pass

    # Raised outside the handler: JSONDecodeError keeps the whole document,
    # and would otherwise stay reachable through __context__.
    raise ScannerOutputError("Scanner output is not valid JSON")


def normalize_path(raw_path: str, source_root: str | None = None) -> str:
    """Convert a reported path to a repository-relative POSIX path.

    Absolute paths are accepted only inside ``source_root``, the fixed mount
    point of the source in the scanner environment.
    """
    path = raw_path.replace("\\", "/")

    if path.startswith("/"):
        root = source_root.rstrip("/") + "/" if source_root else None
        if root is None or not path.startswith(root):
            raise ScannerRecordError("Path is outside the source root")
        path = path[len(root):]

    parts = [part for part in path.split("/") if part not in ("", ".")]

    if not parts or ".." in parts or re.match(r"[A-Za-z]:", parts[0]):
        raise ScannerRecordError("Path is not repository-relative")

    return redact_known_tokens(replace_unsafe_path_characters("/".join(parts)))


def normalize_line_number(value: int | None) -> int | None:
    if value is None or not 0 < value <= MAX_LINE_NUMBER:
        return None
    return value


def build_fingerprint(
    *,
    tool: ScannerTool,
    rule_id: str,
    file_path: str,
    line_number: int | None,
    column: int | None = None,
    commit: str | None = None,
) -> str:
    """Return a deterministic identity for a finding within one scan.

    Only location metadata is hashed. Secret values and code must never be
    added: a hash of a low-entropy secret can be brute-forced.
    """
    identity = json.dumps(
        [
            FINGERPRINT_VERSION,
            tool,
            rule_id,
            file_path,
            line_number,
            column,
            commit,
        ],
        separators=(",", ":"),
    )
    return hashlib.sha256(identity.encode("ascii")).hexdigest()


def collect_findings(
    tool: ScannerTool,
    records: list[Any],
    normalize: Callable[[Any], NormalizedFinding],
    tool_error_count: int = 0,
) -> ScannerParseResult:
    """Normalize records, counting rather than hiding the ones left out."""
    findings: dict[str, NormalizedFinding] = {}
    rejected = 0
    duplicates = 0

    for record in records[:MAX_FINDINGS]:
        try:
            finding = normalize(record)
        except ValueError:  # includes pydantic.ValidationError
            rejected += 1
            continue

        if finding.fingerprint in findings:
            duplicates += 1
        else:
            findings[finding.fingerprint] = finding

    return ScannerParseResult(
        tool=tool,
        findings=tuple(findings.values()),
        rejected_count=rejected,
        duplicate_count=duplicates,
        tool_error_count=tool_error_count,
        truncated=len(records) > MAX_FINDINGS,
    )
