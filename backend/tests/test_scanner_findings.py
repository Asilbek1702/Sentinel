"""Parser output must be storable and readable through the existing API."""

from app.models.finding import Finding
from app.scanners.bandit import parse_bandit_output
from app.scanners.gitleaks import parse_gitleaks_output
from app.models.scan import Scan
from tests.scanners.helpers import (
    FAKE_GITHUB_TOKEN,
    bandit_record,
    bandit_report,
    gitleaks_record,
    gitleaks_report,
)
from tests.test_findings import create_repository, register_and_login


def test_parsed_findings_are_visible_to_owner_only(client, db_session):
    owner = register_and_login(client, "scanner_owner@example.com")
    other = register_and_login(client, "scanner_other@example.com")
    repository = create_repository(client, owner, "scanner-repo")

    scan = Scan(
        repository_id=repository["id"], status="completed", branch="main"
    )
    db_session.add(scan)
    db_session.flush()

    parsed = (
        *parse_bandit_output(
            bandit_report(bandit_record(issue_text="text \x00 \ud800"))
        ).findings,
        *parse_gitleaks_output(gitleaks_report(gitleaks_record())).findings,
    )
    db_session.add_all(
        Finding(scan_id=scan.id, **finding.model_dump()) for finding in parsed
    )
    db_session.commit()

    url = f"/api/v1/findings/scans/{scan.id}"
    response = client.get(url, headers=owner)

    assert response.status_code == 200
    assert response.json()["total"] == 2
    assert FAKE_GITHUB_TOKEN not in response.text
    assert client.get(url, headers=other).status_code == 404
