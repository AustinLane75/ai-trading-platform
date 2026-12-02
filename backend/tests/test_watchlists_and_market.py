from datetime import UTC, datetime

from fastapi.testclient import TestClient
from sqlalchemy import func, select

from app.api.v1 import market
from app.core.db import SessionLocal
from app.modules.market_data import service
from app.modules.market_data.fake import FakeMarketData
from app.modules.market_data.models import Bar
from app.modules.watchlists.service import DEFAULT_SYMBOLS
from tests.conftest import PASSWORD


def default_watchlist(client: TestClient, auth: dict) -> dict:
    return client.get("/api/v1/watchlists", headers=auth).json()[0]


def test_default_watchlist_is_created_once(client: TestClient, auth: dict) -> None:
    first = client.get("/api/v1/watchlists", headers=auth).json()
    second = client.get("/api/v1/watchlists", headers=auth).json()
    assert len(first) == len(second) == 1
    assert sorted(first[0]["symbols"]) == sorted(DEFAULT_SYMBOLS)


def test_add_and_remove_symbol(client: TestClient, auth: dict) -> None:
    wl = default_watchlist(client, auth)
    url = f"/api/v1/watchlists/{wl['id']}/symbols"
    client.delete(f"{url}/AAPL", headers=auth)
    added = client.post(url, json={"symbol": " aapl "}, headers=auth)
    assert added.status_code == 200
    assert "AAPL" in added.json()["symbols"]
    removed = client.delete(f"{url}/AAPL", headers=auth).json()
    assert "AAPL" not in removed["symbols"]


def test_untradable_or_unknown_symbols_are_rejected(client: TestClient, auth: dict) -> None:
    url = f"/api/v1/watchlists/{default_watchlist(client, auth)['id']}/symbols"
    assert client.post(url, json={"symbol": "DELISTED"}, headers=auth).status_code == 422
    assert client.post(url, json={"symbol": "NOPE"}, headers=auth).status_code == 422
    assert client.post(url, json={"symbol": "DROP;TABLE"}, headers=auth).status_code == 422


def test_users_cannot_touch_each_others_watchlists(client: TestClient, auth: dict) -> None:
    mine = default_watchlist(client, auth)
    client.post("/api/v1/auth/register", json={"email": "other@example.com", "password": PASSWORD})
    other_token = client.post(
        "/api/v1/auth/login", json={"email": "other@example.com", "password": PASSWORD}
    ).json()["access_token"]
    other = {"Authorization": f"Bearer {other_token}"}

    url = f"/api/v1/watchlists/{mine['id']}/symbols"
    assert client.post(url, json={"symbol": "AAPL"}, headers=other).status_code == 404
    assert client.delete(f"{url}/SPY", headers=other).status_code == 404
    assert mine["id"] not in [
        w["id"] for w in client.get("/api/v1/watchlists", headers=other).json()
    ]


def test_sync_is_idempotent() -> None:
    fake = FakeMarketData()
    now = datetime(2026, 1, 1, tzinfo=UTC)
    with SessionLocal() as db:
        first = service.sync_daily_bars(db, fake, ["spy", "ZZZZ"], now=now)
        second = service.sync_daily_bars(db, fake, ["SPY"], now=now)
        count = db.scalar(select(func.count()).select_from(Bar))
    assert first.bars_written == 300
    assert first.missing == ["ZZZZ"]
    assert second.bars_written == 300
    assert count == 300


def test_sync_then_bars_and_summary(client: TestClient, auth: dict, monkeypatch) -> None:
    monkeypatch.setattr(market, "_last_sync", {})
    result = client.post("/api/v1/market/sync", headers=auth)
    assert result.status_code == 200
    assert result.json()["symbols"] == len(DEFAULT_SYMBOLS)

    again = client.post("/api/v1/market/sync", headers=auth)
    assert again.status_code == 429

    bars = client.get("/api/v1/market/bars/SPY?limit=50", headers=auth).json()
    assert len(bars) == 50
    assert bars[-1]["sma_200"] is not None
    assert 0 <= bars[-1]["rsi_14"] <= 100

    summary = {
        s["symbol"]: s for s in client.get("/api/v1/market/watchlist-summary", headers=auth).json()
    }
    assert summary["SPY"]["above_sma_200"] is True
    assert summary["SPY"]["last_close"] == bars[-1]["close"]


def test_bars_for_uncached_symbol_is_404(client: TestClient, auth: dict) -> None:
    assert client.get("/api/v1/market/bars/QQQ", headers=auth).status_code == 404
