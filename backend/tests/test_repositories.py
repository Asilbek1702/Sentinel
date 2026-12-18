from sqlalchemy import select

from app.models.repository import Repository


def register_and_login(client, email):
    password = "TestPassword123!"

    register_response = client.post(
        "/api/v1/auth/register",
        json={
            "email": email,
            "password": password,
        },
    )

    assert register_response.status_code == 201

    login_response = client.post(
        "/api/v1/auth/login",
        json={
            "email": email,
            "password": password,
        },
    )

    assert login_response.status_code == 200

    token = login_response.json()["access_token"]

    return {
        "Authorization": f"Bearer {token}"
    }


def test_create_repository(client, db_session):
    headers = register_and_login(
        client,
        "repo_owner@example.com",
    )

    response = client.post(
        "/api/v1/repositories/",
        headers=headers,
        json={
            "name": "sentinel",
            "full_name": "Asilbek1702/sentinel",
            "language": "Python",
            "stars": 10,
        },
    )

    assert response.status_code == 201

    repository = db_session.scalar(
        select(Repository).where(
            Repository.full_name == "Asilbek1702/sentinel"
        )
    )

    assert repository is not None

    current_user_response = client.get(
        "/api/v1/auth/me",
        headers=headers,
    )

    assert current_user_response.status_code == 200

    current_user_id = current_user_response.json()["id"]

    assert repository.user_id == current_user_id


def test_list_only_own_repositories(client):
    owner_headers = register_and_login(
        client,
        "owner@example.com",
    )

    client.post(
        "/api/v1/repositories/",
        headers=owner_headers,
        json={
            "name": "sentinel",
            "full_name": "owner/sentinel",
        },
    )

    another_headers = register_and_login(
        client,
        "another@example.com",
    )

    response = client.get(
        "/api/v1/repositories/",
        headers=another_headers,
    )

    assert response.status_code == 200
    assert response.json() == []


def test_cannot_access_another_users_repository(client):
    owner_headers = register_and_login(
        client,
        "owner2@example.com",
    )

    create_response = client.post(
        "/api/v1/repositories/",
        headers=owner_headers,
        json={
            "name": "private-repo",
            "full_name": "owner/private-repo",
        },
    )

    repository_id = create_response.json()["id"]

    another_headers = register_and_login(
        client,
        "another2@example.com",
    )

    response = client.get(
        f"/api/v1/repositories/{repository_id}",
        headers=another_headers,
    )

    assert response.status_code == 404


def test_cannot_update_another_users_repository(client):
    owner_headers = register_and_login(
        client,
        "owner3@example.com",
    )

    create_response = client.post(
        "/api/v1/repositories/",
        headers=owner_headers,
        json={
            "name": "private-repo",
            "full_name": "owner/private-repo",
        },
    )

    repository_id = create_response.json()["id"]

    another_headers = register_and_login(
        client,
        "another3@example.com",
    )

    response = client.patch(
        f"/api/v1/repositories/{repository_id}",
        headers=another_headers,
        json={
            "name": "hacked-repo",
        },
    )

    assert response.status_code == 404


def test_cannot_delete_another_users_repository(client):
    owner_headers = register_and_login(
        client,
        "owner4@example.com",
    )

    create_response = client.post(
        "/api/v1/repositories/",
        headers=owner_headers,
        json={
            "name": "private-repo",
            "full_name": "owner/private-repo",
        },
    )

    repository_id = create_response.json()["id"]

    another_headers = register_and_login(
        client,
        "another4@example.com",
    )

    response = client.delete(
        f"/api/v1/repositories/{repository_id}",
        headers=another_headers,
    )

    assert response.status_code == 404


def test_same_repository_can_belong_to_different_users(client):
    first_headers = register_and_login(
        client,
        "first@example.com",
    )

    second_headers = register_and_login(
        client,
        "second@example.com",
    )

    payload = {
        "name": "public-repo",
        "full_name": "example/public-repo",
    }

    first_response = client.post(
        "/api/v1/repositories/",
        headers=first_headers,
        json=payload,
    )

    second_response = client.post(
        "/api/v1/repositories/",
        headers=second_headers,
        json=payload,
    )

    assert first_response.status_code == 201
    assert second_response.status_code == 201


def test_duplicate_repository_for_same_user_returns_conflict(client):
    headers = register_and_login(
        client,
        "duplicate@example.com",
    )

    payload = {
        "name": "sentinel",
        "full_name": "owner/sentinel",
    }

    first_response = client.post(
        "/api/v1/repositories/",
        headers=headers,
        json=payload,
    )

    second_response = client.post(
        "/api/v1/repositories/",
        headers=headers,
        json=payload,
    )

    assert first_response.status_code == 201
    assert second_response.status_code == 409
