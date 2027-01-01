"""Dashboard counts and the findings queries behind them."""

import pytest

from app.models.finding import Finding
from app.models.scan import Scan
from tests.test_findings import create_repository, register_and_login


@pytest.fixture
def add_scan(db_session):
    def add(repository, findings=(), **values):
        scan = Scan(
            repository_id=repository["id"],
            **{"branch": "main", "status": "completed"} | values,
        )
        scan.findings = [
            Finding(
                tool=tool,
                rule_id="R1",
                title="Title",
                severity=severity,
                confidence="high",
                file_path="a.py",
                fingerprint=f"{index:064d}",
            )
            for index, (tool, severity) in enumerate(findings)
        ]
        db_session.add(scan)
        db_session.commit()
        return scan

    return add


@pytest.fixture
def owner(client):
    return register_and_login(client, "dashboard@example.com")


def get(client, path, headers, **params):
    response = client.get(f"/api/v1{path}", headers=headers, params=params)
    assert response.status_code == 200
    return response.json()


def test_empty_dashboard(client, owner):
    assert get(client, "/dashboard/", owner) == {
        "repositories": 0,
        "scans": 0,
        "active_scans": 0,
        "findings": {
            "total": 0,
            "by_severity": {
                "critical": 0,
                "high": 0,
                "medium": 0,
                "low": 0,
                "info": 0,
            },
            "by_tool": {},
        },
    }


def test_dashboard_counts_each_problem_once(client, owner, add_scan):
    repository = create_repository(client, owner, "one")
    other = create_repository(client, owner, "two")
    add_scan(repository, [("bandit", "high"), ("gitleaks", "critical")])
    add_scan(repository, [("bandit", "high"), ("gitleaks", "critical")])
    add_scan(other, [("bandit", "low")])
    add_scan(repository, status="running")

    result = get(client, "/dashboard/", owner)

    assert (result["repositories"], result["scans"]) == (2, 4)
    assert result["active_scans"] == 1
    assert result["findings"]["total"] == 3
    assert result["findings"]["by_severity"]["critical"] == 1
    assert result["findings"]["by_tool"] == {"bandit": 2, "gitleaks": 1}


def test_latest_scan_is_chosen_per_tool(client, owner, add_scan):
    repository = create_repository(client, owner, "one")
    add_scan(repository, [("bandit", "high"), ("gitleaks", "critical")])
    # Says nothing about Bandit, and shows that the secret is gone.
    add_scan(repository, scan_type="secrets")

    items = get(client, "/findings/", owner, latest_only=True)["items"]

    assert [item["tool"] for item in items] == ["bandit"]


@pytest.mark.parametrize("status", ["failed", "cancelled", "running"])
def test_unfinished_scans_do_not_replace_results(
    client, owner, add_scan, status
):
    repository = create_repository(client, owner, "one")
    add_scan(repository, [("bandit", "high")])
    add_scan(repository, [("bandit", "low")], status=status)

    summary = get(client, "/findings/summary", owner, latest_only=True)

    assert summary["total"] == summary["by_severity"]["high"] == 1


def test_severity_order(client, owner, add_scan):
    repository = create_repository(client, owner, "one")
    levels = ["low", "critical", "info", "medium", "high"]
    add_scan(repository, [("bandit", level) for level in levels])

    items = get(client, "/findings/", owner, sort="severity")["items"]

    assert [item["severity"] for item in items] == [
        "critical",
        "high",
        "medium",
        "low",
        "info",
    ]


def test_summary_filters(client, owner, add_scan):
    repository = create_repository(client, owner, "one")
    first = add_scan(repository, [("bandit", "high"), ("gitleaks", "low")])
    add_scan(repository, [("bandit", "low")])

    by_scan = get(client, "/findings/summary", owner, scan_id=first.id)
    by_tool = get(client, "/findings/summary", owner, tool="bandit")

    assert by_scan["total"] == 2
    assert by_tool["by_tool"] == {"bandit": 2}


def test_responses_name_the_repository(client, owner, add_scan):
    repository = create_repository(client, owner, "one")
    scan = add_scan(repository, [("bandit", "high")])

    finding = get(client, "/findings/", owner)["items"][0]
    responses = [
        finding,
        get(client, f"/findings/{finding['id']}", owner),
        get(client, f"/findings/scans/{scan.id}", owner)["items"][0],
        get(client, f"/scans/{scan.id}", owner),
        get(client, "/scans/", owner)["items"][0],
    ]

    for response in responses:
        assert response["repository_id"] == repository["id"]
        assert response["repository_name"] == "test-user/one"


def test_other_users_data_is_not_counted(client, owner, add_scan):
    repository = create_repository(client, owner, "one")
    scan = add_scan(repository, [("bandit", "high")])
    other = register_and_login(client, "dashboard_other@example.com")

    dashboard = get(client, "/dashboard/", other)

    assert dashboard["repositories"] == dashboard["scans"] == 0
    assert dashboard["findings"]["total"] == 0
    for params in ({"scan_id": scan.id}, {"latest_only": True}):
        assert get(client, "/findings/summary", other, **params)["total"] == 0


@pytest.mark.parametrize("path", ["/dashboard/", "/findings/summary"])
def test_authentication_is_required(client, path):
    assert client.get(f"/api/v1{path}").status_code == 401
