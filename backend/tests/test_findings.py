from app.models.finding import Finding
from app.models.scan import Scan


def register_and_login(client, email):
    password = "StrongPass123!"

    register_response = client.post(
        "/api/v1/auth/register",
        json={"email": email, "password": password},
    )
    assert register_response.status_code == 201

    login_response = client.post(
        "/api/v1/auth/login",
        json={"email": email, "password": password},
    )
    assert login_response.status_code == 200

    return {
        "Authorization": f"Bearer {login_response.json()['access_token']}"
    }


def create_repository(client, headers, name):
    response = client.post(
        "/api/v1/repositories/",
        headers=headers,
        json={
            "name": name,
            "full_name": f"test-user/{name}",
            "default_branch": "main",
            "visibility": "private",
        },
    )
    assert response.status_code == 201
    return response.json()


def create_scan_with_findings(db_session, repository_id):
    scan = Scan(
        repository_id=repository_id,
        status="completed",
        scan_type="full",
        branch="main",
    )
    db_session.add(scan)
    db_session.flush()

    findings = [
        Finding(
            scan_id=scan.id,
            tool="bandit",
            rule_id="B602",
            title="Subprocess call with shell=True",
            description="Potentially unsafe subprocess call.",
            severity="high",
            confidence="high",
            file_path="app/example.py",
            line_number=12,
            code_snippet="subprocess.call(command, shell=True)",
            cwe="CWE-78",
            recommendation="Avoid shell=True with untrusted input.",
            fingerprint="a" * 64,
        ),
        Finding(
            scan_id=scan.id,
            tool="bandit",
            rule_id="B307",
            title="Use of eval",
            description="Use of eval can execute arbitrary code.",
            severity="medium",
            confidence="medium",
            file_path="app/unsafe.py",
            line_number=8,
            code_snippet="eval(value)",
            cwe="CWE-95",
            recommendation="Use a safe parser.",
            fingerprint="b" * 64,
        ),
        Finding(
            scan_id=scan.id,
            tool="gitleaks",
            rule_id="generic-api-key",
            title="Possible hardcoded secret",
            description="A possible credential was detected.",
            severity="critical",
            confidence="high",
            file_path=".env.example",
            line_number=3,
            code_snippet="[REDACTED]",
            cwe=None,
            recommendation="Rotate the credential and remove it from source.",
            fingerprint="c" * 64,
        ),
    ]
    db_session.add_all(findings)
    db_session.commit()
    return scan, findings


def test_list_scan_findings(client, db_session):
    headers = register_and_login(client, "findings_list@example.com")
    repository = create_repository(client, headers, "findings-list")
    scan, _ = create_scan_with_findings(db_session, repository["id"])

    response = client.get(
        f"/api/v1/findings/scans/{scan.id}",
        headers=headers,
    )

    assert response.status_code == 200
    payload = response.json()
    assert payload["total"] == 3
    assert len(payload["items"]) == 3
    assert payload["skip"] == 0
    assert payload["limit"] == 50


def test_filter_findings_by_severity_and_tool(client, db_session):
    headers = register_and_login(client, "findings_filter@example.com")
    repository = create_repository(client, headers, "findings-filter")
    scan, _ = create_scan_with_findings(db_session, repository["id"])

    response = client.get(
        f"/api/v1/findings/scans/{scan.id}",
        params={"severity": "high", "tool": "bandit"},
        headers=headers,
    )

    assert response.status_code == 200
    payload = response.json()
    assert payload["total"] == 1
    assert payload["items"][0]["rule_id"] == "B602"


def test_findings_pagination(client, db_session):
    headers = register_and_login(client, "findings_page@example.com")
    repository = create_repository(client, headers, "findings-page")
    scan, _ = create_scan_with_findings(db_session, repository["id"])

    response = client.get(
        f"/api/v1/findings/scans/{scan.id}",
        params={"skip": 1, "limit": 1},
        headers=headers,
    )

    assert response.status_code == 200
    payload = response.json()
    assert payload["total"] == 3
    assert len(payload["items"]) == 1
    assert payload["skip"] == 1
    assert payload["limit"] == 1


def test_get_finding_details(client, db_session):
    headers = register_and_login(client, "findings_detail@example.com")
    repository = create_repository(client, headers, "findings-detail")
    _, findings = create_scan_with_findings(db_session, repository["id"])

    response = client.get(
        f"/api/v1/findings/{findings[0].id}",
        headers=headers,
    )

    assert response.status_code == 200
    payload = response.json()
    assert payload["rule_id"] == "B602"
    assert payload["severity"] == "high"
    assert payload["file_path"] == "app/example.py"


def test_user_cannot_read_another_users_findings(client, db_session):
    owner_headers = register_and_login(client, "findings_owner@example.com")
    other_headers = register_and_login(client, "findings_other@example.com")

    repository = create_repository(client, owner_headers, "private-findings")
    scan, findings = create_scan_with_findings(db_session, repository["id"])

    list_response = client.get(
        f"/api/v1/findings/scans/{scan.id}",
        headers=other_headers,
    )
    detail_response = client.get(
        f"/api/v1/findings/{findings[0].id}",
        headers=other_headers,
    )

    assert list_response.status_code == 404
    assert detail_response.status_code == 404


def test_findings_requires_authentication(client):
    response = client.get("/api/v1/findings/scans/1")
    assert response.status_code == 403


def test_invalid_severity_is_rejected(client, db_session):
    headers = register_and_login(client, "findings_invalid@example.com")
    repository = create_repository(client, headers, "findings-invalid")
    scan, _ = create_scan_with_findings(db_session, repository["id"])

    response = client.get(
        f"/api/v1/findings/scans/{scan.id}",
        params={"severity": "urgent"},
        headers=headers,
    )

    assert response.status_code == 422



def test_list_all_findings_for_current_user(client, db_session):
    owner_headers = register_and_login(client, "findings_global_owner@example.com")
    other_headers = register_and_login(client, "findings_global_other@example.com")

    owner_repository = create_repository(client, owner_headers, "global-findings-owner")
    other_repository = create_repository(client, other_headers, "global-findings-other")

    owner_scan, _ = create_scan_with_findings(db_session, owner_repository["id"])
    create_scan_with_findings(db_session, other_repository["id"])

    response = client.get(
        "/api/v1/findings/",
        headers=owner_headers,
    )

    assert response.status_code == 200
    payload = response.json()
    assert payload["total"] == 3
    assert all(item["scan_id"] == owner_scan.id for item in payload["items"])


def test_global_findings_can_filter_by_repository(client, db_session):
    headers = register_and_login(client, "findings_global_filter@example.com")
    repository_a = create_repository(client, headers, "global-filter-a")
    repository_b = create_repository(client, headers, "global-filter-b")

    create_scan_with_findings(db_session, repository_a["id"])
    create_scan_with_findings(db_session, repository_b["id"])

    response = client.get(
        "/api/v1/findings/",
        params={"repository_id": repository_b["id"], "severity": "critical"},
        headers=headers,
    )

    assert response.status_code == 200
    payload = response.json()
    assert payload["total"] == 1
    assert payload["items"][0]["severity"] == "critical"
