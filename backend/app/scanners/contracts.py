"""Internal contracts between scanner parsers and the rest of SENTINEL."""

import re
from functools import partial
from typing import Annotated, Literal

from pydantic import AfterValidator, BaseModel, ConfigDict, Field

from app.scanners.redaction import redact_text
from app.schemas.finding import FindingConfidence, FindingSeverity


ScannerTool = Literal["bandit", "gitleaks"]

MAX_OUTPUT_BYTES = 20 * 1024 * 1024
MAX_FINDINGS = 10_000
MAX_LINE_NUMBER = 2**31 - 1
MAX_PATH_LENGTH = 1_000

# C0/C1 controls (PostgreSQL rejects NUL), bidirectional overrides that can
# disguise displayed text, and lone surrogates that cannot be encoded.
_UNSAFE_CHARACTERS = re.compile(
    "[\x00-\x08\x0b-\x1f\x7f-\x9f"
    "\u200e\u200f\u202a-\u202e\u2066-\u2069\ud800-\udfff]"
)


class ScannerOutputError(Exception):
    """Scanner output as a whole is unusable.

    Messages are fixed strings and never contain scanner output.
    """


class ScannerRecordError(ValueError):
    """A single scanner record is invalid. Never contains its content."""


def replace_unsafe_characters(text: str) -> str:
    return _UNSAFE_CHARACTERS.sub("\ufffd", text)


def replace_unsafe_path_characters(path: str) -> str:
    """Like above, but a path must also stay on a single line."""
    return re.sub(r"[\t\n]", "\ufffd", replace_unsafe_characters(path))


def _safe_text(text: str, limit: int) -> str:
    # Redact before truncating so a cut cannot hide part of a token.
    text = redact_text(replace_unsafe_characters(text)).strip()
    return text if len(text) <= limit else text[: limit - 3] + "..."


def _relative_path(path: str) -> str:
    if (
        path.startswith("/")
        or "\\" in path
        or re.match(r"[A-Za-z]:", path)
        or any(part in ("", ".", "..") for part in path.split("/"))
        or path != replace_unsafe_path_characters(path)
    ):
        raise ValueError("file_path must be a normalized relative path")
    return path


class NormalizedFinding(BaseModel):
    """Validated, redacted finding whose fields match the Finding model.

    Text taken from scanner output is sanitized by the contract itself, so no
    parser can construct a finding that skips redaction or length limits.
    """

    model_config = ConfigDict(
        frozen=True,
        extra="forbid",
        hide_input_in_errors=True,
    )

    tool: ScannerTool
    rule_id: str = Field(pattern=r"^[A-Za-z0-9._-]{1,255}$")
    title: Annotated[
        str,
        AfterValidator(partial(_safe_text, limit=500)),
        Field(min_length=1),
    ]
    description: Annotated[
        str, AfterValidator(partial(_safe_text, limit=4_000))
    ] | None = None
    severity: FindingSeverity
    confidence: FindingConfidence
    file_path: Annotated[
        str,
        Field(max_length=MAX_PATH_LENGTH),
        AfterValidator(_relative_path),
    ]
    line_number: int | None = Field(
        default=None, gt=0, le=MAX_LINE_NUMBER, strict=True
    )
    code_snippet: Annotated[
        str, AfterValidator(partial(_safe_text, limit=2_000))
    ] | None = None
    cwe: str | None = Field(default=None, pattern=r"^CWE-[0-9]{1,6}$")
    # Composed by SENTINEL, never copied from scanner output.
    recommendation: str | None = Field(default=None, max_length=1_000)
    fingerprint: str = Field(pattern=r"^[0-9a-f]{64}$")


class ScannerParseResult(BaseModel):
    """Findings of one tool run plus what had to be left out."""

    model_config = ConfigDict(frozen=True, hide_input_in_errors=True)

    tool: ScannerTool
    findings: tuple[NormalizedFinding, ...]

    # Records dropped because they failed validation.
    rejected_count: int = 0
    # Records identical to an earlier one by fingerprint.
    duplicate_count: int = 0
    # Files the tool reported it could not analyze.
    tool_error_count: int = 0
    # True when the tool returned more than MAX_FINDINGS records.
    truncated: bool = False

    @property
    def is_partial(self) -> bool:
        """Whether an empty or short result must not be read as 'clean'."""
        return bool(
            self.rejected_count or self.tool_error_count or self.truncated
        )
