"""Scan pipeline with the scanners mocked and a real test database."""

from contextlib import contextmanager
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace

import pytest
from pydantic import ValidationError

from app.core.config import Settings, settings
from app.models.finding import Finding
from app.models.repository import Repository
from app.models.scan import Scan
from app.models.user import User
from app.scanners.bandit import parse_bandit_output
from app.scanners.checkout import CheckoutError
from app.scanners.contracts import ScannerOutputError
from app.scanners.gitleaks import parse_gitleaks_output
from app.scanners.sandbox import (
    ScannerCancelledError,
    ScannerExecutionError,
    ScannerTimeoutError,
)
from app.scanners.staging import StagedSource
from app.services import scan_pipeline
from app.services.scan_pipeline import (
    FIXTURE_WARNING,
    STALE_AFTER,
    claim_scan,
    fail_stale_scans,
    finish_scan,
)
from app.services.scan_service import cancel_scan
from app.workers import tasks
from tests.scanners.helpers import (
    FAKE_GITHUB_TOKEN,
    bandit_record,
    bandit_report,
    gitleaks_record,
    gitleaks_report,
)
from tests.test_findings import create_repository, register_and_login


REPORTS = {
    "bandit": parse_bandit_output(bandit_report(bandit_record())),
    "gitleaks": parse_gitleaks_output(gitleaks_report(gitleaks_record())),
}


@pytest.fixture
def repository(db_session):
    user = User(email="pipeline@example.com", hashed_password="unused")
    repository = Repository(user=user, name="r", full_name="o/r")
    db_session.add(repository)
    db_session.commit()
    return repository


@pytest.fixture
def make_scan(db_session, repository):
    def make(**values):
        scan = Scan(
            repository_id=repository.id,
            **{"branch": "main", "status": "queued"} | values,
        )
        db_session.add(scan)
        db_session.commit()
        return scan

    return make


@pytest.fixture
def scanner(monkeypatch, tmp_path):
    """Fake scanners. Replace ``run`` to change what a tool does."""
    (tmp_path / "main.py").write_text("value = 1\n")
    fake = SimpleNamespace(
        tools=[], source=tmp_path, run=lambda tool, _stop: REPORTS[tool]
    )

    def run_scanner(tool, staged, is_cancelled):
        assert staged.path != fake.source
        fake.tools.append(tool)
        return fake.run(tool, is_cancelled)

    monkeypatch.setattr(scan_pipeline, "run_scanner", run_scanner)
    monkeypatch.setattr(settings, "SCANNER_FIXTURE_DIR", tmp_path)
    return fake


@pytest.fixture
def process(db_session, monkeypatch):
    """Run the Celery task body against the test session."""
    monkeypatch.setattr(tasks, "SessionLocal", lambda: db_session)
    monkeypatch.setattr(tasks, "schedule_clean_up", lambda: None)

    def run(scan):
        scan_id = scan.id
        result = tasks.process_scan(scan_id)
        db_session.expire_all()
        return result, db_session.get(Scan, scan_id)

    return run


def count_findings(db_session, scan):
    return db_session.query(Finding).filter_by(scan_id=scan.id).count()


@pytest.mark.parametrize(
    ("scan_type", "tools"),
    [
        ("full", ["bandit", "gitleaks"]),
        ("sast", ["bandit"]),
        ("secrets", ["gitleaks"]),
    ],
)
def test_scan_type_selects_tools(
    db_session, make_scan, scanner, process, scan_type, tools
):
    result, scan = process(make_scan(scan_type=scan_type))

    assert scanner.tools == tools
    assert result == {"scan_id": scan.id, "status": "completed"}
    assert scan.status == "completed"
    assert scan.started_at <= scan.finished_at
    assert scan.error_message is None
    assert scan.warning_message == FIXTURE_WARNING
    assert count_findings(db_session, scan) == len(tools)


def test_no_findings_is_a_successful_scan(
    db_session, make_scan, scanner, process
):
    scanner.run = lambda _tool, _stop: parse_bandit_output(bandit_report())

    _, scan = process(make_scan())

    assert scan.status == "completed"
    assert count_findings(db_session, scan) == 0


@pytest.fixture
def checkout(monkeypatch, scanner, tmp_path):
    """Scan the repository itself, with the download replaced by a fake."""
    fake = SimpleNamespace(
        calls=[], error=None, staged=StagedSource(path=tmp_path / "staged")
    )

    @contextmanager
    def checked_out_repository(url, branch, commit, is_cancelled):
        fake.calls.append((url, branch, commit))
        assert is_cancelled() is False
        if fake.error:
            raise fake.error
        yield fake.staged

    monkeypatch.setattr(settings, "SCANNER_FIXTURE_DIR", None)
    monkeypatch.setattr(
        scan_pipeline, "checked_out_repository", checked_out_repository
    )
    return fake


def test_repository_is_checked_out_by_default(
    db_session, make_scan, repository, scanner, checkout, process
):
    repository.url = "https://github.com/o/r"
    checkout.staged.commit = "a" * 40

    _, scan = process(make_scan(branch="develop"))

    assert checkout.calls == [("https://github.com/o/r", "develop", None)]
    assert scan.status == "completed"
    assert scan.commit_hash == "a" * 40
    assert scan.warning_message is None
    assert count_findings(db_session, scan) == 2


def test_requested_commit_is_kept(make_scan, scanner, checkout, process):
    _, scan = process(make_scan(commit_hash="b" * 40))

    assert checkout.calls[0][2] == "b" * 40
    assert scan.commit_hash == "b" * 40


def test_submodules_are_reported_as_not_covered(
    make_scan, scanner, checkout, process
):
    checkout.staged.skipped_submodules = 2

    _, scan = process(make_scan())

    assert scan.warning_message == "Incomplete scan (submodules skipped: 2)."


@pytest.mark.parametrize(
    ("error", "message"),
    [
        (
            CheckoutError("The repository is too large"),
            "Source could not be prepared: The repository is too large.",
        ),
        (
            ScannerExecutionError("Docker is not available"),
            "Source could not be prepared: Docker is not available.",
        ),
    ],
)
def test_checkout_failure_fails_the_scan(
    make_scan, scanner, checkout, process, error, message
):
    checkout.error = error

    _, scan = process(make_scan())

    assert scanner.tools == []
    assert (scan.status, scan.error_message) == ("failed", message)


def test_unsupported_scan_type_fails(make_scan, scanner, process):
    _, scan = process(make_scan(scan_type="dependencies"))

    assert scanner.tools == []
    assert scan.status == "failed"
    assert "not supported" in scan.error_message


def test_unusable_source_fails(make_scan, scanner, process, monkeypatch):
    monkeypatch.setattr(
        settings, "SCANNER_FIXTURE_DIR", scanner.source / "missing"
    )

    _, scan = process(make_scan())

    assert scan.status == "failed"
    assert scan.error_message == (
        "Source could not be prepared: Source is not a directory."
    )


@pytest.mark.parametrize(
    "error",
    [
        ScannerTimeoutError("Scanner exceeded its time limit"),
        ScannerExecutionError("Scanner failed with exit code 137"),
        ScannerOutputError("Scanner output is not valid JSON"),
    ],
)
def test_failed_tool_fails_the_scan_but_keeps_other_findings(
    db_session, make_scan, scanner, process, error
):
    def run(tool, _stop):
        if tool == "bandit":
            raise error
        return REPORTS[tool]

    scanner.run = run

    _, scan = process(make_scan())

    assert scan.status == "failed"
    assert scan.error_message == f"Scanner failure (bandit: {error})."
    assert count_findings(db_session, scan) == 1


def test_incomplete_coverage_is_reported(make_scan, scanner, process):
    partial = parse_bandit_output(
        bandit_report(
            bandit_record(filename="/etc/passwd"),
            errors=[{"filename": "private-name.py", "reason": "syntax"}],
        )
    )
    scanner.run = lambda _tool, _stop: partial

    _, scan = process(make_scan(scan_type="sast"))

    assert scan.status == "completed"
    assert scan.warning_message == (
        f"{FIXTURE_WARNING} Incomplete scan (files bandit could not "
        "analyze: 1; invalid bandit records dropped: 1)."
    )


def test_duplicate_delivery_does_not_scan_twice(
    db_session, make_scan, scanner, process
):
    _, scan = process(make_scan())
    result, scan = process(scan)

    assert result["status"] == "completed"
    assert scanner.tools == ["bandit", "gitleaks"]
    assert count_findings(db_session, scan) == 2


def test_only_one_worker_can_claim_a_scan(db_session, make_scan):
    scan = make_scan()

    assert claim_scan(db_session, scan.id) is True
    assert claim_scan(db_session, scan.id) is False


@pytest.mark.parametrize("status", ["cancelled", "running", "failed"])
def test_scan_that_is_not_queued_is_left_alone(
    make_scan, scanner, process, status
):
    result, scan = process(make_scan(status=status))

    assert result["status"] == scan.status == status
    assert scanner.tools == []


def test_missing_scan(scanner, process):
    assert tasks.process_scan(2**31 - 1)["status"] == "not_found"


@pytest.mark.parametrize("tool_notices", [True, False])
def test_cancellation_during_a_scan_wins(
    db_session, make_scan, repository, scanner, process, tool_notices
):
    scan = make_scan()

    def run(tool, is_cancelled):
        assert is_cancelled() is False
        cancel_scan(db_session, scan.id, repository.user_id)
        assert is_cancelled() is True
        if tool_notices:
            raise ScannerCancelledError("Scan was cancelled")
        return REPORTS[tool]

    scanner.run = run

    result, scan = process(scan)

    assert result["status"] == scan.status == "cancelled"
    assert scanner.tools == ["bandit"]
    assert count_findings(db_session, scan) == 0


def test_cancellation_after_the_last_tool_wins(
    db_session, make_scan, repository, scanner, process
):
    scan = make_scan(scan_type="sast")

    def run(tool, _stop):
        cancel_scan(db_session, scan.id, repository.user_id)
        return REPORTS[tool]

    scanner.run = run

    _, scan = process(scan)

    assert scan.status == "cancelled"
    assert count_findings(db_session, scan) == 0


def test_repeated_findings_are_stored_once(db_session, make_scan):
    scan = make_scan(status="running")

    finish_scan(
        db_session, scan.id, results=[REPORTS["bandit"], REPORTS["bandit"]]
    )

    assert count_findings(db_session, scan) == 1


def test_unexpected_error_fails_the_scan_safely(
    db_session, make_scan, scanner, process
):
    def run(_tool, _stop):
        raise RuntimeError("internal detail")

    scanner.run = run
    scan = make_scan()
    scan_id = scan.id

    with pytest.raises(RuntimeError):
        process(scan)

    db_session.expire_all()
    scan = db_session.get(Scan, scan_id)
    assert scan.status == "failed"
    assert "internal detail" not in scan.error_message


def test_only_interrupted_scans_are_expired(db_session, make_scan):
    now = datetime.now(timezone.utc)
    old = now - STALE_AFTER - timedelta(minutes=1)
    stale = make_scan(status="running", started_at=old)
    active = make_scan(status="running", started_at=now)
    queued = make_scan()

    assert fail_stale_scans(db_session) == 1

    db_session.expire_all()
    assert stale.status == "failed"
    assert "interrupted" in stale.error_message
    assert (active.status, queued.status) == ("running", "queued")


def test_scan_results_are_visible_to_owner_only(
    client, db_session, scanner, process, monkeypatch
):
    monkeypatch.setattr(
        "app.api.v1.scans.process_scan.delay",
        lambda _scan_id: SimpleNamespace(id="synthetic-task"),
    )
    owner = register_and_login(client, "pipeline_owner@example.com")
    other = register_and_login(client, "pipeline_other@example.com")
    repository = create_repository(client, owner, "pipeline-repo")

    created = client.post(
        f"/api/v1/scans/repositories/{repository['id']}",
        headers=owner,
        json={},
    ).json()
    assert created["warning_message"] is None
    process(db_session.get(Scan, created["id"]))

    scan_url = f"/api/v1/scans/{created['id']}"
    scan = client.get(scan_url, headers=owner).json()
    findings = client.get(
        f"/api/v1/findings/scans/{created['id']}", headers=owner
    )

    assert scan["status"] == "completed"
    assert scan["warning_message"] == FIXTURE_WARNING
    assert {item["tool"] for item in findings.json()["items"]} == {
        "bandit",
        "gitleaks",
    }
    assert FAKE_GITHUB_TOKEN not in findings.text
    assert client.get(scan_url, headers=other).status_code == 404
    assert (
        client.post(f"{scan_url}/cancel", headers=other).status_code == 404
    )


def make_settings(value):
    return Settings(
        _env_file=None,
        POSTGRES_PASSWORD="synthetic",
        SECRET_KEY="synthetic",
        SCANNER_FIXTURE_DIR=value,
    )


@pytest.mark.parametrize("value", [None, "", "  "])
def test_fixture_directory_is_disabled_by_default(value):
    assert make_settings(value).SCANNER_FIXTURE_DIR is None


def test_fixture_directory_must_be_absolute(tmp_path):
    assert make_settings(str(tmp_path)).SCANNER_FIXTURE_DIR == tmp_path

    with pytest.raises(ValidationError):
        make_settings("relative/path")
