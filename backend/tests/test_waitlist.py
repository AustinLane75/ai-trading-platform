import pytest
from fastapi.testclient import TestClient
from sqlalchemy import func, select

from app.core.db import SessionLocal
from app.modules.waitlist import service
from app.modules.waitlist.models import WaitlistSignup

URL = "/api/v1/waitlist"


@pytest.fixture(autouse=True)
def _fresh_limits() -> None:
    service.reset_rate_limits()


def count() -> int:
    with SessionLocal() as db:
        return db.scalar(select(func.count()).select_from(WaitlistSignup)) or 0


def test_public_signup_is_stored_once(client: TestClient) -> None:
    first = client.post(URL, json={"email": "Pat@Example.com", "interest": "learning"})
    assert first.status_code == 200
    assert "on the list" in first.json()["message"]
    again = client.post(URL, json={"email": "pat@example.com"})
    # Same answer either way, so the form can't reveal who signed up.
    assert again.json() == first.json()
    assert count() == 1


def test_rejects_bad_email_and_unknown_fields(client: TestClient) -> None:
    assert client.post(URL, json={"email": "not-an-email"}).status_code == 422
    assert client.post(URL, json={"email": "a@example.com", "name": "x"}).status_code == 422
    assert client.post(URL, json={"email": "a@example.com", "interest": "yolo"}).status_code == 422


def test_honeypot_stores_nothing(client: TestClient) -> None:
    r = client.post(URL, json={"email": "bot@example.com", "website": "http://spam"})
    assert r.status_code == 200
    assert count() == 0


def test_rate_limited_per_address(client: TestClient) -> None:
    for i in range(service.PER_HOUR):
        assert client.post(URL, json={"email": f"p{i}@example.com"}).status_code == 200
    blocked = client.post(URL, json={"email": "late@example.com"})
    assert blocked.status_code == 429


def test_rate_window_expires() -> None:
    for _ in range(service.PER_HOUR):
        service.check_rate("1.2.3.4", now=0)
    with pytest.raises(service.TooManyError):
        service.check_rate("1.2.3.4", now=10)
    service.check_rate("1.2.3.4", now=3700)  # an hour later it's fine again


def test_only_the_owner_sees_signups(client: TestClient, auth: dict) -> None:
    client.post(URL, json={"email": "pat@example.com", "interest": "automating"})
    client.post(URL, json={"email": "sam@example.com"})
    # The first account created is the owner when OWNER_EMAILS is empty.
    assert client.get(f"{URL}/access", headers=auth).json() == {"owner": True}
    body = client.get(URL, headers=auth).json()
    assert body["total"] == 2
    assert body["last_7_days"] == 2
    assert body["by_interest"] == {"automating": 1, "not_given": 1}
    assert body["signups"][0]["email"] == "sam@example.com"

    creds = {"email": "second@example.com", "password": "another-long-password"}
    client.post("/api/v1/auth/register", json=creds)
    token = client.post("/api/v1/auth/login", json=creds).json()["access_token"]
    other = {"Authorization": f"Bearer {token}"}
    assert client.get(URL, headers=other).status_code == 403
    assert client.get(f"{URL}/access", headers=other).json() == {"owner": False}


def test_owner_emails_setting(client: TestClient, auth: dict, monkeypatch) -> None:
    from app.core.config import get_settings

    monkeypatch.setattr(get_settings(), "owner_emails", "someone-else@example.com")
    assert client.get(URL, headers=auth).status_code == 403


def test_signups_list_requires_sign_in(client: TestClient) -> None:
    assert client.get(URL).status_code == 401
