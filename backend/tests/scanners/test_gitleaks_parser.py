import json

import pytest

from app.scanners.contracts import ScannerOutputError
from app.scanners.gitleaks import parse_gitleaks_output
from app.scanners.redaction import REDACTED
from tests.scanners.helpers import (
    FAKE_GITHUB_TOKEN,
    FAKE_PASSWORD,
    gitleaks_record,
    gitleaks_report,
)


def test_parses_finding():
    result = parse_gitleaks_output(gitleaks_report(gitleaks_record()))

    assert result.is_partial is False
    (finding,) = result.findings
    assert finding.tool == "gitleaks"
    assert finding.rule_id == "github-pat"
    assert finding.title == "Possible secret detected (github-pat)"
    assert finding.description == "Uncovered a GitHub Personal Access Token."
    assert finding.severity == "critical"
    assert finding.confidence == "high"
    assert finding.file_path == "config/settings.py"
    assert finding.line_number == 3
    assert finding.code_snippet == REDACTED
    assert finding.cwe == "CWE-798"


@pytest.mark.parametrize(
    ("rule_id", "levels"),
    [
        ("private-key", ("critical", "high")),
        ("generic-api-key", ("medium", "low")),
        ("some-future-rule", ("high", "high")),
    ],
)
def test_level_policy(rule_id, levels):
    record = gitleaks_record(RuleID=rule_id)

    (finding,) = parse_gitleaks_output(gitleaks_report(record)).findings

    assert (finding.severity, finding.confidence) == levels


@pytest.mark.parametrize("secret", [FAKE_GITHUB_TOKEN, FAKE_PASSWORD])
def test_secret_and_author_never_reach_the_result(secret):
    record = gitleaks_record(
        Secret=secret,
        Match=f"x = {secret}",
        Message=secret,
        Description=f"Found {secret}",
        File=f"dump/{secret}.txt",
        Fragment={"Raw": secret},
    )

    serialized = parse_gitleaks_output(
        gitleaks_report(record)
    ).model_dump_json()

    assert secret not in serialized
    assert "author@example.com" not in serialized
    assert "Synthetic Author" not in serialized


def test_fingerprint_does_not_depend_on_the_secret():
    first, second = (
        parse_gitleaks_output(
            gitleaks_report(gitleaks_record(Secret=value, Match=value))
        ).findings[0]
        for value in ("synthetic-one", "synthetic-two")
    )

    assert first.fingerprint == second.fingerprint


def test_same_location_in_different_commits_is_distinct():
    result = parse_gitleaks_output(
        gitleaks_report(
            gitleaks_record(Commit="a" * 40),
            gitleaks_record(Commit="b" * 40),
            gitleaks_record(Commit="b" * 40),
        )
    )

    assert len(result.findings) == 2
    assert result.duplicate_count == 1


def test_empty_report_is_successful():
    result = parse_gitleaks_output(b"[]")

    assert result.findings == ()
    assert result.is_partial is False


def test_invalid_records_are_counted():
    result = parse_gitleaks_output(
        gitleaks_report(
            gitleaks_record(),
            gitleaks_record(File="/etc/passwd"),
            gitleaks_record(RuleID="bad rule"),
            gitleaks_record(StartLine=True),
            None,
        )
    )

    assert len(result.findings) == 1
    assert result.rejected_count == 4


@pytest.mark.parametrize("report", [None, {}, {"results": []}, "text"])
def test_unexpected_structure_is_an_error(report):
    with pytest.raises(ScannerOutputError):
        parse_gitleaks_output(json.dumps(report).encode())
