"""Runs one scanner in the sandbox and returns normalized findings."""

from collections.abc import Callable

from app.scanners.bandit import parse_bandit_output
from app.scanners.contracts import ScannerParseResult, ScannerTool
from app.scanners.gitleaks import parse_gitleaks_output
from app.scanners.sandbox import (
    REPOSITORY_MOUNT,
    SCAN_ROOT,
    run_in_sandbox,
)
from app.scanners.staging import StagedSource


# A repository must not be able to hide findings, so in-repository
# configuration, ignore files and suppression comments are all disabled.
_COMMANDS: dict[ScannerTool, tuple[str, ...]] = {
    "bandit": (
        "bandit",
        # Otherwise a progress bar is mixed into the report on stdout when
        # there are more than 50 files.
        "--quiet",
        "--recursive",
        "--format=json",
        "--exit-zero",
        "--ignore-nosec",
        "--ini=/etc/sentinel/bandit.ini",
        # Replaces the default exclusions such as .tox and .eggs.
        "--exclude=/nonexistent",
        REPOSITORY_MOUNT,
    ),
    "gitleaks": (
        "gitleaks",
        "dir",
        "--no-banner",
        "--redact=100",
        "--ignore-gitleaks-allow",
        "--config=/etc/sentinel/gitleaks.toml",
        "--report-format=json",
        "--report-path=-",
        "--exit-code=0",
        SCAN_ROOT,
    ),
}

_PARSERS: dict[ScannerTool, Callable[..., ScannerParseResult]] = {
    "bandit": parse_bandit_output,
    "gitleaks": parse_gitleaks_output,
}


def run_scanner(
    tool: ScannerTool,
    source: StagedSource,
    is_cancelled: Callable[[], bool] | None = None,
) -> ScannerParseResult:
    """Scan a staged tree.

    Raises ScannerExecutionError if the tool did not finish (or its subclass
    ScannerCancelledError) and ScannerOutputError if its report is unusable.
    """
    output = run_in_sandbox(
        _COMMANDS[tool], source.path, is_cancelled=is_cancelled
    )
    return _PARSERS[tool](output, source_root=REPOSITORY_MOUNT)
