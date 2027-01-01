import pytest
from pydantic import ValidationError

from app.models.finding import Finding
from app.scanners import normalization
from app.scanners.contracts import (
    NormalizedFinding,
    ScannerOutputError,
    ScannerRecordError,
)
from app.scanners.normalization import (
    build_fingerprint,
    load_json,
    normalize_line_number,
    normalize_path,
)
from tests.scanners.helpers import FAKE_GITHUB_TOKEN, FAKE_PASSWORD


def make_finding(**overrides):
    return NormalizedFinding(
        **{
            "tool": "bandit",
            "rule_id": "B602",
            "title": "Title",
            "severity": "high",
            "confidence": "high",
            "file_path": "app/a.py",
            "fingerprint": "a" * 64,
            **overrides,
        }
    )


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("app/a.py", "app/a.py"),
        ("./app//./a.py", "app/a.py"),
        ("app\\a.py", "app/a.py"),
        ("/src/app/a.py", "app/a.py"),
        ("a\x00\nb.py", "a\ufffd\ufffdb.py"),
    ],
)
def test_normalize_path(raw, expected):
    assert normalize_path(raw, "/src") == expected


@pytest.mark.parametrize(
    "raw",
    [
        "",
        ".",
        "/src",
        "/etc/passwd",
        "/src-other/a.py",
        "/src/../etc/passwd",
        "../a.py",
        "app/../../a.py",
        "..\\..\\a.py",
        "C:\\Windows\\a.py",
        "//host/share",
    ],
)
def test_normalize_path_rejects_escapes(raw):
    with pytest.raises(ScannerRecordError):
        normalize_path(raw, "/src")


def test_absolute_path_is_rejected_without_source_root():
    with pytest.raises(ScannerRecordError):
        normalize_path("/src/a.py")


def test_normalize_path_redacts_tokens():
    assert FAKE_GITHUB_TOKEN not in normalize_path(f"{FAKE_GITHUB_TOKEN}.txt")


@pytest.mark.parametrize(
    ("value", "expected"),
    [(1, 1), (None, None), (0, None), (-5, None), (2**31, None)],
)
def test_normalize_line_number(value, expected):
    assert normalize_line_number(value) == expected


def test_fingerprint_is_stable_and_sensitive_to_every_part():
    base = {
        "tool": "bandit",
        "rule_id": "B602",
        "file_path": "a.py",
        "line_number": 1,
        "column": 2,
        "commit": None,
    }
    changes = [
        {},
        {"tool": "gitleaks"},
        {"rule_id": "B603"},
        {"file_path": "b.py"},
        {"line_number": 2},
        {"column": 3},
        {"commit": "a" * 40},
    ]

    fingerprints = {build_fingerprint(**base | change) for change in changes}

    assert len(fingerprints) == len(changes)
    # Pinned: changing the algorithm must be a deliberate decision.
    assert build_fingerprint(**base) == (
        "a56985fde2fdcd200afad81d79207818e2b6e5a9554b8c1ac6e69e009d53fb71"
    )


@pytest.mark.parametrize(
    "raw",
    [
        b"",
        b"{not json",
        b"\xff\xfe",
        b"[" * 200_000,
        b"9" * 5_000,
        b'{"secret": "' + FAKE_PASSWORD.encode(),
    ],
)
def test_malformed_json_is_reported_without_content(raw):
    with pytest.raises(ScannerOutputError) as error:
        load_json(raw)

    assert str(error.value) == "Scanner output is not valid JSON"
    assert error.value.__context__ is None
    assert error.value.__cause__ is None


def test_oversized_output_is_rejected(monkeypatch):
    monkeypatch.setattr(normalization, "MAX_OUTPUT_BYTES", 10)

    with pytest.raises(ScannerOutputError, match="size limit"):
        load_json(b"[" + b" " * 10 + b"]")


def test_contract_redacts_and_bounds_text():
    finding = make_finding(
        title="t" * 600,
        description=f"password: {FAKE_PASSWORD}",
        code_snippet="a b\x00 " * 2_000,
    )

    assert len(finding.title) == 500
    assert FAKE_PASSWORD not in finding.description
    assert len(finding.code_snippet) == 2_000
    assert "\x00" not in finding.code_snippet


@pytest.mark.parametrize(
    "overrides",
    [
        {"file_path": "/etc/passwd"},
        {"file_path": "a/../b"},
        {"file_path": "a\\b"},
        {"file_path": "a\nb"},
        {"file_path": "a" * 1_001},
        {"title": " "},
        {"line_number": 0},
        {"line_number": True},
        {"severity": "blocker"},
        {"rule_id": "bad rule"},
        {"cwe": "78"},
        {"fingerprint": "xyz"},
        {"raw_secret": "x"},
    ],
)
def test_contract_rejects_invalid_values(overrides):
    with pytest.raises(ValidationError):
        make_finding(**overrides)


def test_validation_error_message_hides_input():
    with pytest.raises(ValidationError) as error:
        make_finding(cwe=FAKE_PASSWORD)

    assert FAKE_PASSWORD not in str(error.value)


def test_contract_fields_match_finding_model():
    columns = {column.name for column in Finding.__table__.columns}

    assert set(NormalizedFinding.model_fields) == columns - {
        "id",
        "scan_id",
        "created_at",
    }
