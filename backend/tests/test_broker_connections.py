"""Each user's own Alpaca paper account: connect, isolation, encryption, disconnect."""

from datetime import date

import pytest
from fastapi.testclient import TestClient
from pydantic import SecretStr
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.modules.auth.models import User
from app.modules.broker import connections
from app.modules.broker.client import BrokerNotConfiguredError
from app.modules.broker.models import BrokerConnection
from app.modules.execution.models import StrategyPosition
from app.modules.strategies import service as strategies
from app.modules.strategies.models import Strategy
from app.modules.strategies.schemas import TrendPullbackConfig

KEY = "PKTESTKEY1234ABCD"
SECRET = "s3cretSECRETs3cretSECRETs3cret42"
URL = "/api/v1/me/broker"


@pytest.fixture(autouse=True)
def alpaca_accepts(monkeypatch) -> dict[str, str]:
    """Pretend Alpaca: any key starting with PK is valid; its account follows the key."""
    accounts = {KEY: "PA111", "PKOTHERKEY9999ZZZZ": "PA222"}

    def verify(api_key: str, secret_key: str) -> str:
        if api_key not in accounts:
            raise connections.InvalidKeysError("Alpaca didn't accept these keys.")
        return accounts[api_key]

    monkeypatch.setattr(connections, "verify_keys", verify)
    return accounts


def second_user(client: TestClient) -> dict[str, str]:
    body = {"email": "second@example.com", "password": "correct-horse-battery"}
    client.post("/api/v1/auth/register", json=body)
    token = client.post("/api/v1/auth/login", json=body).json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


def test_needs_sign_in(client: TestClient) -> None:
    assert client.get(URL).status_code == 401
    assert client.put(URL, json={"api_key_id": KEY, "secret_key": SECRET}).status_code == 401


def test_connect_stores_keys_encrypted_and_never_returns_the_secret(
    client: TestClient, auth: dict, db: Session
) -> None:
    assert client.get(URL, headers=auth).json()["connected"] is False
    r = client.put(URL, headers=auth, json={"api_key_id": KEY, "secret_key": SECRET})
    assert r.status_code == 200
    body = r.json()
    assert body["connected"] is True and body["source"] == "own"
    assert body["account_number"] == "PA111" and body["key_hint"] == "ABCD"
    assert SECRET not in r.text and KEY not in r.text
    row = db.scalar(select(BrokerConnection))
    assert row is not None
    assert KEY not in row.api_key_enc and SECRET not in row.secret_key_enc
    keys = connections.keys_for(db, row.user_id)
    assert keys is not None and (keys.api_key, keys.secret_key) == (KEY, SECRET)


def test_rejected_keys_are_not_saved(client: TestClient, auth: dict, db: Session) -> None:
    r = client.put(URL, headers=auth, json={"api_key_id": "PKWRONGKEY0000", "secret_key": SECRET})
    assert r.status_code == 400
    assert "didn't accept" in r.json()["detail"]
    assert db.scalar(select(BrokerConnection)) is None


def test_keys_with_odd_characters_are_refused(client: TestClient, auth: dict) -> None:
    r = client.put(URL, headers=auth, json={"api_key_id": "PK<script>12345", "secret_key": SECRET})
    assert r.status_code == 422


def test_users_never_share_an_account(client: TestClient, auth: dict, db: Session) -> None:
    client.put(URL, headers=auth, json={"api_key_id": KEY, "secret_key": SECRET})
    other = second_user(client)
    assert client.get(URL, headers=other).json()["connected"] is False
    second = db.scalar(select(User).where(User.email == "second@example.com"))
    assert second is not None
    with pytest.raises(BrokerNotConfiguredError):
        connections.broker_for(db, second.id)


def test_switching_accounts_is_blocked_while_trades_are_open(
    client: TestClient, auth: dict, db: Session
) -> None:
    client.put(URL, headers=auth, json={"api_key_id": KEY, "secret_key": SECRET})
    user = db.scalar(select(User))
    assert user is not None
    s = strategies.create(db, user.id, "Mine", TrendPullbackConfig())
    position = StrategyPosition(
        user_id=user.id, strategy_id=s.id, symbol="SPY", qty=1, status="open",
        atr_at_entry=1, entry_price=100, entry_date=date(2026, 12, 1),
    )  # fmt: skip
    db.add(position)
    db.commit()
    other = {"api_key_id": "PKOTHERKEY9999ZZZZ", "secret_key": SECRET}
    assert client.put(URL, headers=auth, json=other).status_code == 409
    # New keys for the same account are fine (e.g. after regenerating them at Alpaca).
    assert client.put(URL, headers=auth, json={"api_key_id": KEY, "secret_key": SECRET}).is_success


def test_disconnect_forgets_keys_and_pauses_running_strategies(
    client: TestClient, auth: dict, db: Session
) -> None:
    client.put(URL, headers=auth, json={"api_key_id": KEY, "secret_key": SECRET})
    user = db.scalar(select(User))
    assert user is not None
    s = strategies.create(db, user.id, "Mine", TrendPullbackConfig())
    s.status = "active"
    db.commit()
    r = client.delete(URL, headers=auth)
    assert r.json() == {"paused_strategies": 1}
    db.expire_all()
    assert db.get(Strategy, s.id).status == "paused"
    assert db.scalar(select(BrokerConnection)) is None


def test_deleting_the_account_deletes_the_keys(client: TestClient, auth: dict, db: Session) -> None:
    client.put(URL, headers=auth, json={"api_key_id": KEY, "secret_key": SECRET})
    r = client.post(
        "/api/v1/auth/delete-account",
        headers={**auth, "X-CSRF-Protection": "1"},
        json={"password": "correct-horse-battery"},
    )
    assert r.is_success
    assert db.scalar(select(BrokerConnection)) is None


def test_only_the_owner_falls_back_to_the_server_keys(
    client: TestClient, auth: dict, db: Session, monkeypatch
) -> None:
    monkeypatch.setattr(get_settings(), "alpaca_api_key", SecretStr("PKSERVERKEY00000"))
    monkeypatch.setattr(get_settings(), "alpaca_secret_key", SecretStr(SECRET))
    owner = client.get(URL, headers=auth).json()
    assert owner == {**owner, "connected": True, "source": "server"}
    other = second_user(client)
    assert client.get(URL, headers=other).json()["connected"] is False
    assert len(connections.connected_user_ids(db)) == 1


def test_unconnected_users_are_asked_to_connect(unconfigured_client: TestClient) -> None:
    body = {"email": "new@example.com", "password": "correct-horse-battery"}
    unconfigured_client.post("/api/v1/auth/register", json=body)
    token = unconfigured_client.post("/api/v1/auth/login", json=body).json()["access_token"]
    r = unconfigured_client.get("/api/v1/account", headers={"Authorization": f"Bearer {token}"})
    assert r.status_code == 503
    assert r.json()["code"] == "broker_not_configured"
    assert "Connect it in Settings" in r.json()["detail"]


@pytest.mark.parametrize(
    ("status", "message"), [(401, "didn't accept"), (403, "didn't accept"), (None, "reach Alpaca")]
)
def test_verify_tells_wrong_keys_from_alpaca_being_down(
    monkeypatch, status: int | None, message: str
) -> None:
    from app.modules.broker.client import BrokerError

    class Cause(Exception):
        status_code = status

    class Broken:
        def __init__(self, *_: str) -> None: ...

        def get_account(self):
            raise BrokerError("nope") from Cause()

    monkeypatch.undo()  # use the real verify_keys, not the autouse fake
    monkeypatch.setattr(connections, "AlpacaBroker", Broken)
    with pytest.raises(connections.InvalidKeysError, match=message):
        connections.verify_keys(KEY, SECRET)
