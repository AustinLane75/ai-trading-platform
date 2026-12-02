from fastapi.testclient import TestClient

from tests.helpers import bars_frame, pullback_closes, store_bars

URL = "/api/v1/strategies"


def create(client: TestClient, auth: dict, **config) -> dict:
    response = client.post(URL, json={"name": "Pullback", "config": config}, headers=auth)
    assert response.status_code == 201, response.text
    return response.json()


def other_user(client: TestClient) -> dict:
    creds = {"email": "someone@example.com", "password": "another-long-password"}
    client.post("/api/v1/auth/register", json=creds)
    token = client.post("/api/v1/auth/login", json=creds).json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


def test_create_with_defaults(client: TestClient, auth: dict) -> None:
    s = create(client, auth)
    assert s["status"] == "draft"
    assert s["version"] == 1
    assert s["config"]["sma_slow"] == 200
    assert client.get(URL, headers=auth).json()[0]["id"] == s["id"]


def test_requires_login(client: TestClient) -> None:
    assert client.get(URL).status_code == 401


def test_invalid_config_is_rejected(client: TestClient, auth: dict) -> None:
    bad = client.post(
        URL, json={"name": "x", "config": {"sma_fast": 200, "sma_slow": 100}}, headers=auth
    )
    assert bad.status_code == 422
    unknown = client.post(URL, json={"name": "x", "config": {"leverage": 10}}, headers=auth)
    assert unknown.status_code == 422


def test_editing_config_adds_a_version(client: TestClient, auth: dict) -> None:
    s = create(client, auth)
    same = client.patch(f"{URL}/{s['id']}", json={"name": "Renamed"}, headers=auth).json()
    assert same["version"] == 1 and same["name"] == "Renamed"
    config = {**s["config"], "rsi_entry_max": 35}
    edited = client.patch(f"{URL}/{s['id']}", json={"config": config}, headers=auth).json()
    assert edited["version"] == 2
    assert edited["config"]["rsi_entry_max"] == 35


def test_lifecycle(client: TestClient, auth: dict) -> None:
    s = create(client, auth)
    assert client.post(f"{URL}/{s['id']}/pause", headers=auth).status_code == 409
    assert client.post(f"{URL}/{s['id']}/activate", headers=auth).json()["status"] == "active"
    assert client.post(f"{URL}/{s['id']}/pause", headers=auth).json()["status"] == "paused"
    assert client.post(f"{URL}/{s['id']}/retire", headers=auth).json()["status"] == "retired"
    assert client.post(f"{URL}/{s['id']}/activate", headers=auth).status_code == 409
    assert client.get(URL, headers=auth).json() == []  # retired are hidden
    assert client.post(f"{URL}/{s['id']}/delete", headers=auth).status_code == 422


def test_users_cannot_see_each_others_strategies(client: TestClient, auth: dict) -> None:
    s = create(client, auth)
    them = other_user(client)
    assert client.get(URL, headers=them).json() == []
    assert client.get(f"{URL}/{s['id']}", headers=them).status_code == 404
    assert client.post(f"{URL}/{s['id']}/activate", headers=them).status_code == 404
    assert client.patch(f"{URL}/{s['id']}", json={"name": "x"}, headers=them).status_code == 404


def test_preview_places_nothing(client: TestClient, auth: dict, db, broker) -> None:
    store_bars(db, "SPY", bars_frame(pullback_closes()))
    response = client.post(f"{URL}/preview", json={}, headers=auth)
    assert response.status_code == 200
    body = response.json()
    assert body["symbols_checked"] == 20
    assert [s["symbol"] for s in body["signals"]] == ["SPY"]
    assert "AAPL" in body["symbols_without_data"]
    assert broker.placed == {}


def test_risk_settings_defaults_and_update(client: TestClient, auth: dict) -> None:
    settings = client.get("/api/v1/risk/settings", headers=auth).json()
    assert settings == {
        "max_position_pct": 10,
        "max_exposure_pct": 100,
        "max_daily_loss_pct": 3,
        "max_open_positions": 10,
        "trading_enabled": True,
    }
    new = {
        "max_position_pct": 5,
        "max_exposure_pct": 50,
        "max_daily_loss_pct": 2,
        "max_open_positions": 4,
    }
    updated = client.put("/api/v1/risk/settings", json=new, headers=auth).json()
    assert updated == {**new, "trading_enabled": True}
    margin = client.put(
        "/api/v1/risk/settings", json={**new, "max_exposure_pct": 200}, headers=auth
    )
    assert margin.status_code == 422  # no margin, ever
    # Toggling the kill switch is not done through settings.
    sneaky = client.put(
        "/api/v1/risk/settings", json={**new, "trading_enabled": False}, headers=auth
    )
    assert sneaky.status_code == 422


def test_kill_switch_roundtrip(client: TestClient, auth: dict) -> None:
    on = client.post("/api/v1/risk/kill-switch", json={"engaged": True}, headers=auth).json()
    assert on["trading_enabled"] is False
    assert client.get("/api/v1/risk/settings", headers=auth).json()["trading_enabled"] is False
    off = client.post("/api/v1/risk/kill-switch", json={"engaged": False}, headers=auth).json()
    assert off["trading_enabled"] is True


def test_kill_switch_works_without_alpaca_keys(unconfigured_client: TestClient) -> None:
    creds = {"email": "k@example.com", "password": "a-long-enough-password"}
    unconfigured_client.post("/api/v1/auth/register", json=creds)
    token = unconfigured_client.post("/api/v1/auth/login", json=creds).json()["access_token"]
    response = unconfigured_client.post(
        "/api/v1/risk/kill-switch",
        json={"engaged": True},
        headers={"Authorization": f"Bearer {token}"},
    )
    assert response.status_code == 200
