from fastapi.testclient import TestClient

from tests.conftest import PASSWORD


def auth_header(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def test_register_returns_user_without_password(client: TestClient) -> None:
    response = client.post(
        "/api/v1/auth/register", json={"email": "New@Example.com", "password": PASSWORD}
    )
    assert response.status_code == 201
    body = response.json()
    assert body["email"] == "new@example.com"
    assert "password" not in str(body)


def test_register_rejects_short_password(client: TestClient) -> None:
    response = client.post(
        "/api/v1/auth/register", json={"email": "a@example.com", "password": "short"}
    )
    assert response.status_code == 422


def test_register_rejects_duplicate_email(client: TestClient, registered_user: dict) -> None:
    response = client.post("/api/v1/auth/register", json=registered_user)
    assert response.status_code == 409


def test_login_and_me(client: TestClient, tokens: dict) -> None:
    assert tokens["token_type"] == "bearer"
    response = client.get("/api/v1/me", headers=auth_header(tokens["access_token"]))
    assert response.status_code == 200
    assert response.json()["email"] == "austin@example.com"


def test_login_wrong_password(client: TestClient, registered_user: dict) -> None:
    response = client.post(
        "/api/v1/auth/login",
        json={"email": registered_user["email"], "password": "wrong-password-123"},
    )
    assert response.status_code == 401


def test_login_unknown_email_gives_same_error(client: TestClient) -> None:
    response = client.post(
        "/api/v1/auth/login", json={"email": "nobody@example.com", "password": PASSWORD}
    )
    assert response.status_code == 401
    assert response.json()["detail"] == "Incorrect email or password"


def test_me_requires_token(client: TestClient) -> None:
    assert client.get("/api/v1/me").status_code == 401
    assert client.get("/api/v1/me", headers=auth_header("garbage")).status_code == 401


def test_refresh_rotates_and_old_token_stops_working(client: TestClient, tokens: dict) -> None:
    first = client.post("/api/v1/auth/refresh", json={"refresh_token": tokens["refresh_token"]})
    assert first.status_code == 200
    new_tokens = first.json()
    assert new_tokens["refresh_token"] != tokens["refresh_token"]

    reused = client.post("/api/v1/auth/refresh", json={"refresh_token": tokens["refresh_token"]})
    assert reused.status_code == 401

    # Reusing an old token is treated as theft: the newer session is revoked too.
    after_theft = client.post(
        "/api/v1/auth/refresh", json={"refresh_token": new_tokens["refresh_token"]}
    )
    assert after_theft.status_code == 401


def test_logout_revokes_refresh_token(client: TestClient, tokens: dict) -> None:
    response = client.post("/api/v1/auth/logout", json={"refresh_token": tokens["refresh_token"]})
    assert response.status_code == 204
    again = client.post("/api/v1/auth/refresh", json={"refresh_token": tokens["refresh_token"]})
    assert again.status_code == 401


def test_registration_can_be_closed(client: TestClient, monkeypatch) -> None:
    from app.core.config import get_settings

    monkeypatch.setattr(get_settings(), "allow_registration", False)
    response = client.post(
        "/api/v1/auth/register", json={"email": "late@example.com", "password": PASSWORD}
    )
    assert response.status_code == 403
