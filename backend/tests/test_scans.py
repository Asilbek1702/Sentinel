from types import SimpleNamespace
from uuid import uuid4

import pytest


@pytest.fixture(autouse=True)
def mock_celery_task(monkeypatch):
    def fake_delay(scan_id):
        return SimpleNamespace(
            id=str(uuid4()),
        )

    monkeypatch.setattr(
        "app.api.v1.scans.process_scan.delay",
        fake_delay,
    )

def register_and_login(client, email):
    password = "StrongPass123!"

    client.post(
        "/api/v1/auth/register",
        json={
            "email": email,
            "password": password,
        },
    )

    response = client.post(
        "/api/v1/auth/login",
        json={
            "email": email,
            "password": password,
        },
    )

    assert response.status_code == 200

    token = response.json()["access_token"]

    return {
        "Authorization": f"Bearer {token}"
    }


def create_repository(client, headers, name="test-repo"):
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


def test_create_scan(client):
    headers = register_and_login(
        client,
        "scan_create@example.com",
    )

    repository = create_repository(client, headers)

    response = client.post(
        f"/api/v1/scans/repositories/{repository['id']}",
        headers=headers,
        json={
            "scan_type": "full",
        },
    )

    assert response.status_code == 202

    data = response.json()

    assert data["repository_id"] == repository["id"]
    assert data["status"] == "queued"
    assert data["scan_type"] == "full"
    assert data["branch"] == "main"
    assert data["commit_hash"] is None
    assert data["celery_task_id"] is not None


def test_create_scan_uses_repository_default_branch(client):
    headers = register_and_login(
        client,
        "scan_branch@example.com",
    )

    repository_response = client.post(
        "/api/v1/repositories/",
        headers=headers,
        json={
            "name": "develop-repo",
            "full_name": "test-user/develop-repo",
            "default_branch": "develop",
            "visibility": "private",
        },
    )

    assert repository_response.status_code == 201

    repository = repository_response.json()

    response = client.post(
        f"/api/v1/scans/repositories/{repository['id']}",
        headers=headers,
        json={},
    )

    assert response.status_code == 202
    assert response.json()["branch"] == "develop"


def test_list_only_own_scans(client):
    user1_headers = register_and_login(
        client,
        "scan_user1@example.com",
    )

    user2_headers = register_and_login(
        client,
        "scan_user2@example.com",
    )

    repository1 = create_repository(
        client,
        user1_headers,
        "user1-repo",
    )

    repository2 = create_repository(
        client,
        user2_headers,
        "user2-repo",
    )

    client.post(
        f"/api/v1/scans/repositories/{repository1['id']}",
        headers=user1_headers,
        json={},
    )

    client.post(
        f"/api/v1/scans/repositories/{repository2['id']}",
        headers=user2_headers,
        json={},
    )

    response = client.get(
        "/api/v1/scans/",
        headers=user1_headers,
    )

    assert response.status_code == 200

    data = response.json()

    assert data["total"] == 1
    assert len(data["items"]) == 1
    assert data["items"][0]["repository_id"] == repository1["id"]


def test_cannot_create_scan_for_another_users_repository(client):
    user1_headers = register_and_login(
        client,
        "scan_owner@example.com",
    )

    user2_headers = register_and_login(
        client,
        "scan_attacker@example.com",
    )

    repository = create_repository(
        client,
        user1_headers,
        "private-repo",
    )

    response = client.post(
        f"/api/v1/scans/repositories/{repository['id']}",
        headers=user2_headers,
        json={},
    )

    assert response.status_code == 404


def test_cannot_access_another_users_scan(client):
    user1_headers = register_and_login(
        client,
        "scan_private_owner@example.com",
    )

    user2_headers = register_and_login(
        client,
        "scan_private_attacker@example.com",
    )

    repository = create_repository(
        client,
        user1_headers,
        "private-scan-repo",
    )

    scan_response = client.post(
        f"/api/v1/scans/repositories/{repository['id']}",
        headers=user1_headers,
        json={},
    )

    scan_id = scan_response.json()["id"]

    response = client.get(
        f"/api/v1/scans/{scan_id}",
        headers=user2_headers,
    )

    assert response.status_code == 404


def test_cancel_queued_scan(client):
    headers = register_and_login(
        client,
        "scan_cancel@example.com",
    )

    repository = create_repository(client, headers)

    scan_response = client.post(
        f"/api/v1/scans/repositories/{repository['id']}",
        headers=headers,
        json={},
    )

    scan_id = scan_response.json()["id"]

    response = client.post(
        f"/api/v1/scans/{scan_id}/cancel",
        headers=headers,
    )

    assert response.status_code == 200

    data = response.json()

    assert data["status"] == "cancelled"
    assert data["finished_at"] is not None



def test_cannot_cancel_completed_scan(client, db_session):
    headers = register_and_login(
        client,
        "scan_completed@example.com",
    )

    repository = create_repository(client, headers)

    scan_response = client.post(
        f"/api/v1/scans/repositories/{repository['id']}",
        headers=headers,
        json={},
    )

    assert scan_response.status_code == 202

    scan_id = scan_response.json()["id"]

    from sqlalchemy import select
    from app.models.scan import Scan

    scan = db_session.scalar(
        select(Scan).where(Scan.id == scan_id)
    )

    assert scan is not None

    scan.status = "completed"
    db_session.commit()

    response = client.post(
        f"/api/v1/scans/{scan_id}/cancel",
        headers=headers,
    )

    assert response.status_code == 404

