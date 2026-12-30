from datetime import UTC, datetime, timedelta

from fastapi.testclient import TestClient
from sqlalchemy import func, select, update

from app.core.db import SessionLocal
from app.modules.auth import service
from app.modules.auth.models import SecurityEvent, User
from app.modules.strategies.models import Strategy
from tests.conftest import PASSWORD

CSRF = {"X-CSRF-Protection": "1"}


def use_cookie(client: TestClient, value: str | None) -> None:
    client.cookies.clear()
    if value:
        client.cookies.set("atp_refresh", value)


def auth_header(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def kinds(email: str | None = None) -> list[str]:
    with SessionLocal() as db:
        q = select(SecurityEvent.kind).order_by(SecurityEvent.created_at)
        if email:
            q = q.join(User, User.id == SecurityEvent.user_id).where(User.email == email)
        return list(db.scalars(q))


# --- registering ---------------------------------------------------------------


def test_register_never_echoes_the_password(client: TestClient) -> None:
    response = client.post(
        "/api/v1/auth/register", json={"email": "New@Example.com", "password": PASSWORD}
    )
    assert response.status_code == 201
    assert "password" not in response.text
    with SessionLocal() as db:
        assert db.scalar(select(User.email)) == "new@example.com"


def test_register_rejects_short_password(client: TestClient) -> None:
    response = client.post(
        "/api/v1/auth/register", json={"email": "a@example.com", "password": "short"}
    )
    assert response.status_code == 422


def test_register_does_not_reveal_existing_accounts(
    client: TestClient, registered_user: dict
) -> None:
    fresh = client.post(
        "/api/v1/auth/register", json={"email": "other@example.com", "password": PASSWORD}
    )
    taken = client.post(
        "/api/v1/auth/register", json={"email": "austin@example.com", "password": "x" * 20}
    )
    assert taken.status_code == fresh.status_code == 201
    assert taken.json() == fresh.json()
    # The existing account's password is untouched.
    assert client.post("/api/v1/auth/login", json=registered_user).status_code == 200


def test_registration_can_be_closed(client: TestClient, monkeypatch) -> None:
    from app.core.config import get_settings

    monkeypatch.setattr(get_settings(), "allow_registration", False)
    response = client.post(
        "/api/v1/auth/register", json={"email": "late@example.com", "password": PASSWORD}
    )
    assert response.status_code == 403


def test_register_is_rate_limited(client: TestClient) -> None:
    codes = [
        client.post(
            "/api/v1/auth/register", json={"email": f"u{i}@example.com", "password": PASSWORD}
        ).status_code
        for i in range(11)
    ]
    assert codes[:10] == [201] * 10
    assert codes[10] == 429


# --- signing in ----------------------------------------------------------------


def test_login_and_me(client: TestClient, tokens: dict) -> None:
    assert tokens["token_type"] == "bearer"
    assert "refresh_token" not in tokens  # it only travels in the cookie
    response = client.get("/api/v1/me", headers=auth_header(tokens["access_token"]))
    assert response.status_code == 200
    assert response.json()["email"] == "austin@example.com"


def test_login_sets_a_locked_down_cookie(client: TestClient, registered_user: dict) -> None:
    response = client.post("/api/v1/auth/login", json=registered_user)
    cookie = response.headers["set-cookie"].lower()
    for part in ("atp_refresh=", "httponly", "samesite=strict", "path=/api/v1/auth"):
        assert part in cookie
    assert "secure" not in cookie  # off outside production, so http://localhost works
    assert response.headers["cache-control"] == "no-store"


def test_cookie_is_secure_in_production(
    client: TestClient, registered_user: dict, monkeypatch
) -> None:
    from app.core.config import get_settings

    monkeypatch.setattr(get_settings(), "environment", "production")
    response = client.post("/api/v1/auth/login", json=registered_user)
    assert "secure" in response.headers["set-cookie"].lower()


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


def _wrong(client: TestClient, email: str) -> int:
    return client.post(
        "/api/v1/auth/login", json={"email": email, "password": "wrong-password-123"}
    ).status_code


def test_account_locks_after_five_wrong_passwords(
    client: TestClient, registered_user: dict
) -> None:
    assert [_wrong(client, "austin@example.com") for _ in range(5)] == [401] * 5
    locked = client.post("/api/v1/auth/login", json=registered_user)
    assert locked.status_code == 429
    assert "15 minutes" in locked.json()["detail"]
    assert "locked" in kinds("austin@example.com")

    # After the lockout passes, the right password works and the counter resets.
    with SessionLocal() as db:
        db.execute(update(User).values(locked_until=datetime.now(UTC) - timedelta(seconds=1)))
        db.commit()
    assert client.post("/api/v1/auth/login", json=registered_user).status_code == 200
    with SessionLocal() as db:
        assert db.scalar(select(User.failed_logins)) == 0


def test_unknown_emails_lock_the_same_way(client: TestClient) -> None:
    # Otherwise "does it lock?" would reveal whether an email has an account.
    assert [_wrong(client, "nobody@example.com") for _ in range(6)] == [401] * 5 + [429]


def test_login_is_rate_limited_per_address(client: TestClient) -> None:
    codes = [_wrong(client, f"n{i}@example.com") for i in range(31)]
    assert codes[-1] == 429
    assert set(codes[:30]) == {401}


# --- sessions --------------------------------------------------------------------


def test_refresh_uses_the_cookie_and_rotates(client: TestClient, tokens: dict) -> None:
    old_cookie = client.cookies.get("atp_refresh")
    first = client.post("/api/v1/auth/refresh", headers=CSRF)
    assert first.status_code == 200
    assert first.json()["access_token"]
    new_cookie = client.cookies.get("atp_refresh")
    assert new_cookie != old_cookie

    # Reusing the old token is treated as theft: every session for the user ends.
    use_cookie(client, old_cookie)
    assert client.post("/api/v1/auth/refresh", headers=CSRF).status_code == 401
    use_cookie(client, new_cookie)
    assert client.post("/api/v1/auth/refresh", headers=CSRF).status_code == 401
    assert "token_reuse" in kinds("austin@example.com")


def test_refresh_and_logout_need_the_csrf_header(client: TestClient, tokens: dict) -> None:
    assert client.post("/api/v1/auth/refresh").status_code == 403
    assert client.post("/api/v1/auth/logout").status_code == 403
    assert client.post("/api/v1/auth/refresh", headers=CSRF).status_code == 200


def test_refresh_without_cookie(client: TestClient) -> None:
    assert client.post("/api/v1/auth/refresh", headers=CSRF).status_code == 401


def test_logout_revokes_and_clears_the_cookie(client: TestClient, tokens: dict) -> None:
    cookie = client.cookies.get("atp_refresh")
    response = client.post("/api/v1/auth/logout", headers=CSRF)
    assert response.status_code == 204
    assert client.cookies.get("atp_refresh") is None
    use_cookie(client, cookie)
    assert client.post("/api/v1/auth/refresh", headers=CSRF).status_code == 401


# --- password change and account deletion -----------------------------------------


def test_change_password_signs_out_other_sessions(
    client: TestClient, registered_user: dict, auth: dict
) -> None:
    other_device = TestClient(client.app)
    assert other_device.post("/api/v1/auth/login", json=registered_user).status_code == 200

    bad = client.post(
        "/api/v1/auth/password",
        json={"current_password": "nope-nope-nope", "new_password": "a-brand-new-password"},
        headers=auth,
    )
    assert bad.status_code == 400

    ok = client.post(
        "/api/v1/auth/password",
        json={"current_password": PASSWORD, "new_password": "a-brand-new-password"},
        headers=auth,
    )
    assert ok.status_code == 200
    # This device gets a fresh session; the other device's is gone.
    assert client.post("/api/v1/auth/refresh", headers=CSRF).status_code == 200
    assert other_device.post("/api/v1/auth/refresh", headers=CSRF).status_code == 401
    # Old password no longer works; new one does.
    assert client.post("/api/v1/auth/login", json=registered_user).status_code == 401
    new = {"email": registered_user["email"], "password": "a-brand-new-password"}
    assert client.post("/api/v1/auth/login", json=new).status_code == 200
    assert "password_changed" in kinds("austin@example.com")


def test_change_password_requires_a_long_new_password(client: TestClient, auth: dict) -> None:
    response = client.post(
        "/api/v1/auth/password",
        json={"current_password": PASSWORD, "new_password": "short"},
        headers=auth,
    )
    assert response.status_code == 422


def test_delete_account_removes_everything(client: TestClient, auth: dict) -> None:
    created = client.post("/api/v1/strategies", json={"name": "Mine"}, headers=auth)
    assert created.status_code == 201

    wrong = client.post("/api/v1/auth/delete-account", json={"password": "nope"}, headers=auth)
    assert wrong.status_code == 400

    gone = client.post("/api/v1/auth/delete-account", json={"password": PASSWORD}, headers=auth)
    assert gone.status_code == 204
    with SessionLocal() as db:
        assert db.scalar(select(func.count()).select_from(User)) == 0
        assert db.scalar(select(func.count()).select_from(Strategy)) == 0
        assert db.scalar(select(func.count()).select_from(SecurityEvent)) == 0
    assert client.get("/api/v1/me", headers=auth).status_code == 401
    assert client.post("/api/v1/auth/refresh", headers=CSRF).status_code == 401


# --- security log ---------------------------------------------------------------


def test_security_events_list_only_your_own(
    client: TestClient, registered_user: dict, auth: dict
) -> None:
    _wrong(client, "austin@example.com")
    _wrong(client, "someone-else@example.com")
    events = client.get("/api/v1/me/security-events", headers=auth).json()
    assert [e["kind"] for e in events] == ["login_failed", "login", "register"]
    assert events[0]["ip"] == "testclient"
    assert all("email" not in e for e in events)


def test_unknown_email_failures_are_logged_without_a_user() -> None:
    with SessionLocal() as db:
        try:
            service.authenticate(db, "ghost@example.com", "whatever", service.Client(ip="1.2.3.4"))
        except service.AuthError:
            pass
        event = db.scalar(select(SecurityEvent))
        assert event is not None
        assert (event.kind, event.email, event.user_id, event.ip) == (
            "login_failed",
            "ghost@example.com",
            None,
            "1.2.3.4",
        )
