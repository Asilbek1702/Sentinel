import pytest

from app.api.v1.session import REFRESH_COOKIE
from app.core.config import settings


CREDENTIALS = {
    "email": "session@example.com",
    "password": "StrongPass123!",
}
URL = "/api/v1/auth/session"


@pytest.fixture
def session(client):
    client.post("/api/v1/auth/register", json=CREDENTIALS)
    response = client.post(URL, json=CREDENTIALS)
    assert response.status_code == 200
    return response


def test_refresh_token_is_only_in_a_protected_cookie(session):
    cookie = session.headers["set-cookie"].lower()

    assert set(session.json()) == {"access_token", "token_type"}
    assert "httponly" in cookie
    assert "samesite=strict" in cookie
    assert "path=/api/v1/auth/session" in cookie
    assert session.cookies[REFRESH_COOKIE] not in session.text
    assert session.headers["cache-control"] == "no-store"


def test_cookie_is_secure_outside_debug(client, monkeypatch):
    client.post("/api/v1/auth/register", json=CREDENTIALS)
    monkeypatch.setattr(settings, "DEBUG", False)

    response = client.post(URL, json=CREDENTIALS)

    assert "secure" in response.headers["set-cookie"].lower()


def test_access_token_works(client, session):
    token = session.json()["access_token"]

    response = client.get(
        "/api/v1/auth/me", headers={"Authorization": f"Bearer {token}"}
    )

    assert response.json()["email"] == CREDENTIALS["email"]


def test_wrong_password_creates_no_session(client, session):
    client.cookies.clear()

    response = client.post(URL, json=CREDENTIALS | {"password": "wrong"})

    assert response.status_code == 401
    assert "set-cookie" not in response.headers


def test_refresh_rotates_the_cookie(client, session):
    old = session.cookies[REFRESH_COOKIE]

    response = client.post(f"{URL}/refresh")

    assert response.status_code == 200
    assert set(response.json()) == {"access_token", "token_type"}
    assert response.cookies[REFRESH_COOKIE] != old

    client.cookies.clear()
    reused = client.post(
        f"{URL}/refresh", headers={"Cookie": f"{REFRESH_COOKIE}={old}"}
    )
    assert reused.status_code == 401


def test_refresh_requires_a_session(client):
    assert client.post(f"{URL}/refresh").status_code == 401


def test_logout_revokes_the_token_and_removes_the_cookie(client, session):
    token = session.cookies[REFRESH_COOKIE]

    assert client.delete(URL).status_code == 204
    assert REFRESH_COOKIE not in client.cookies

    reused = client.post(
        f"{URL}/refresh", headers={"Cookie": f"{REFRESH_COOKIE}={token}"}
    )
    assert reused.status_code == 401


def test_logout_without_a_session_is_harmless(client):
    assert client.delete(URL).status_code == 204
