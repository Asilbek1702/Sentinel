import json

import pytest

from app.scanners import normalization
from app.scanners.bandit import parse_bandit_output
from app.scanners.contracts import ScannerOutputError
from app.scanners.redaction import REDACTED
from tests.scanners.helpers import (
    FAKE_PASSWORD,
    bandit_record,
    bandit_report,
)


def test_parses_finding():
    result = parse_bandit_output(bandit_report(bandit_record()))

    assert result.is_partial is False
    (finding,) = result.findings
    assert finding.tool == "bandit"
    assert finding.rule_id == "B602"
    assert finding.title == (
        "subprocess call with shell=True identified, security issue."
    )
    assert finding.severity == "high"
    assert finding.confidence == "high"
    assert finding.file_path == "app/example.py"
    assert finding.line_number == 12
    assert finding.code_snippet == "subprocess.call(command, shell=True)"
    assert finding.cwe == "CWE-78"
    assert finding.recommendation == (
        "See https://bandit.readthedocs.io/en/1.9.4/plugins/"
        "b602_subprocess_popen_with_shell_equals_true.html"
    )


def test_empty_report_is_successful():
    result = parse_bandit_output(bandit_report())

    assert result.findings == ()
    assert result.is_partial is False


@pytest.mark.parametrize(
    ("level", "severity", "confidence"),
    [
        ("HIGH", "high", "high"),
        ("MEDIUM", "medium", "medium"),
        ("LOW", "low", "low"),
        ("UNDEFINED", "info", "low"),
    ],
)
def test_level_mapping(level, severity, confidence):
    record = bandit_record(issue_severity=level, issue_confidence=level)

    (finding,) = parse_bandit_output(bandit_report(record)).findings

    assert (finding.severity, finding.confidence) == (severity, confidence)


@pytest.mark.parametrize("rule_id", ["B105", "B106", "B107"])
def test_password_rules_never_expose_the_password(rule_id):
    record = bandit_record(
        test_id=rule_id,
        issue_text=f"Possible hardcoded password: '{FAKE_PASSWORD}'",
        code=f"12 password = '{FAKE_PASSWORD}'\n",
    )

    result = parse_bandit_output(bandit_report(record))

    assert result.findings[0].code_snippet == REDACTED
    assert FAKE_PASSWORD not in result.model_dump_json()


def test_secrets_near_other_findings_are_not_exposed():
    record = bandit_record(
        issue_text=f"Something about '{FAKE_PASSWORD}'",
        code=f"11 # {FAKE_PASSWORD}\n"
        f"12 login(user, '{FAKE_PASSWORD}')\n"
        f"13 {FAKE_PASSWORD}\n",
    )

    result = parse_bandit_output(bandit_report(record))

    assert result.findings[0].code_snippet == f'login(user, "{REDACTED}")'
    assert FAKE_PASSWORD not in result.model_dump_json()


def test_invalid_records_are_counted_not_hidden():
    report = bandit_report(
        bandit_record(),
        bandit_record(filename="../../etc/passwd"),
        bandit_record(issue_severity="CRITICAL"),
        bandit_record(line_number="12"),
        "not an object",
        {},
    )

    result = parse_bandit_output(report)

    assert len(result.findings) == 1
    assert result.rejected_count == 5
    assert result.is_partial is True


def test_files_bandit_could_not_analyze_are_counted():
    report = bandit_report(
        errors=[{"filename": "bad.py", "reason": "syntax error"}]
    )

    result = parse_bandit_output(report)

    assert result.tool_error_count == 1
    assert result.is_partial is True


def test_duplicates_are_collapsed_but_columns_are_distinct():
    report = bandit_report(
        bandit_record(),
        bandit_record(),
        bandit_record(col_offset=40),
    )

    result = parse_bandit_output(report)

    assert len(result.findings) == 2
    assert result.duplicate_count == 1


def test_findings_are_capped(monkeypatch):
    monkeypatch.setattr(normalization, "MAX_FINDINGS", 2)
    report = bandit_report(
        *(bandit_record(line_number=line) for line in range(1, 5))
    )

    result = parse_bandit_output(report)

    assert len(result.findings) == 2
    assert result.truncated is True
    assert result.is_partial is True


def test_absolute_paths_require_matching_source_root():
    report = bandit_report(bandit_record(filename="/src/app/a.py"))

    assert parse_bandit_output(report).rejected_count == 1
    assert (
        parse_bandit_output(report, "/src").findings[0].file_path
        == "app/a.py"
    )


def test_untrusted_link_and_cwe_are_dropped():
    record = bandit_record(
        more_info="https://bandit.readthedocs.io.evil.example/x",
        issue_cwe={"id": "78"},
    )

    (finding,) = parse_bandit_output(bandit_report(record)).findings

    assert finding.recommendation is None
    assert finding.cwe is None


@pytest.mark.parametrize(
    "report",
    [[], None, {}, {"results": []}, {"results": {}, "errors": []}],
)
def test_unexpected_structure_is_an_error(report):
    with pytest.raises(ScannerOutputError):
        parse_bandit_output(json.dumps(report).encode())
