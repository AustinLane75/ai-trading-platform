from fastapi.testclient import TestClient

from app.modules.market_data.fake import FakeMarketData

URL = "/api/v1/backtests"
# FakeMarketData returns 300 daily bars from 2025-01-02 for every symbol.
BODY = {"config": {}, "end": "2025-10-28"}


def body(**changes) -> dict:
    return {**BODY, "start": "2024-10-01", **changes}


def other_user(client: TestClient) -> dict:
    creds = {"email": "someone@example.com", "password": "another-long-password"}
    client.post("/api/v1/auth/register", json=creds)
    token = client.post("/api/v1/auth/login", json=creds).json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


def test_run_downloads_history_and_reports_three_periods_vs_spy(
    client: TestClient, auth: dict, market_data: FakeMarketData
) -> None:
    client.get("/api/v1/watchlists", headers=auth)  # default watchlist
    response = client.post(URL, json=body(), headers=auth)
    assert response.status_code == 201, response.text
    run = response.json()
    results = run["results"]
    assert [s["name"] for s in results["segments"]] == ["full", "train", "validation", "test"]
    assert results["benchmark_symbol"] == "SPY"
    full = results["segments"][0]
    assert full["benchmark"]["total_return"] > 0  # the fake market only goes up
    assert results["equity"][0]["strategy"] == 100_000
    assert len(results["symbols"]) == 20
    assert any("Survivorship" in n for n in results["notes"])
    assert run["params"]["slippage_bps"] == 5
    assert run["params"]["risk_limits"]["max_position_pct"] == 10
    assert market_data.calls  # older history was requested

    listed = client.get(URL, headers=auth).json()
    assert listed[0]["id"] == run["id"]
    assert listed[0]["benchmark_return"] == full["benchmark"]["total_return"]
    assert client.get(f"{URL}/{run['id']}", headers=auth).status_code == 200


def test_runs_a_saved_strategy(client: TestClient, auth: dict) -> None:
    client.get("/api/v1/watchlists", headers=auth)
    s = client.post("/api/v1/strategies", json={"name": "Mine", "config": {}}, headers=auth).json()
    run = client.post(URL, json=body(config=None, strategy_id=s["id"]), headers=auth).json()
    assert run["name"] == "Mine"
    assert run["strategy_id"] == s["id"]


def test_validation(client: TestClient, auth: dict) -> None:
    short = client.post(URL, json=body(start="2025-06-01"), headers=auth)
    assert short.status_code == 422
    assert "at least one year" in short.text
    both = client.post(
        URL, json=body(strategy_id="00000000-0000-0000-0000-000000000000"), headers=auth
    )
    assert both.status_code == 422
    early = client.post(URL, json=body(start="2010-01-01"), headers=auth)
    assert early.status_code == 422
    future = client.post(URL, json=body(end="2999-01-01"), headers=auth)
    assert future.status_code == 422


def test_no_data_is_explained(client: TestClient, auth: dict, market_data) -> None:
    market_data.unknown = frozenset(["ZZZZ"]) | frozenset(
        client.get("/api/v1/watchlists", headers=auth).json()[0]["symbols"]
    )
    response = client.post(URL, json=body(), headers=auth)
    assert response.status_code == 422
    assert "No price history" in response.json()["detail"]


def test_users_only_see_their_own_runs(client: TestClient, auth: dict) -> None:
    client.get("/api/v1/watchlists", headers=auth)
    run = client.post(URL, json=body(), headers=auth).json()
    them = other_user(client)
    assert client.get(URL, headers=them).json() == []
    assert client.get(f"{URL}/{run['id']}", headers=them).status_code == 404
    assert client.delete(f"{URL}/{run['id']}", headers=them).status_code == 404
    assert client.delete(f"{URL}/{run['id']}", headers=auth).status_code == 204
    assert client.get(URL, headers=auth).json() == []


def test_unsaved_rules_can_be_named(client: TestClient, auth: dict) -> None:
    client.get("/api/v1/watchlists", headers=auth)
    rules = {"rsi_entry_max": 35}
    named = client.post(URL, json=body(config=rules, name="Mine: RSI 35"), headers=auth).json()
    assert (named["name"], named["strategy_id"]) == ("Mine: RSI 35", None)
