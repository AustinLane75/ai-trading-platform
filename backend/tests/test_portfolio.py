from fastapi.testclient import TestClient

from app.modules.broker.fake import FakeBroker


def test_account_requires_login(client: TestClient) -> None:
    assert client.get("/api/v1/account").status_code == 401


def test_account(client: TestClient, auth: dict) -> None:
    body = client.get("/api/v1/account", headers=auth).json()
    assert body["environment"] == "paper"
    assert body["equity"] == 101_250.0
    assert body["day_pl"] == 500.0


def test_positions_orders_and_history(client: TestClient, auth: dict) -> None:
    positions = client.get("/api/v1/portfolio/positions", headers=auth).json()
    assert positions[0]["symbol"] == "SPY"

    orders = client.get("/api/v1/orders?status=closed", headers=auth).json()
    assert orders[0]["status"] == "filled"
    assert client.get("/api/v1/orders?status=open", headers=auth).json() == []

    history = client.get("/api/v1/portfolio/equity-history?period=3M", headers=auth).json()
    assert history["timeframe"] == "1D"
    assert len(history["points"]) == 5


def test_invalid_period_is_rejected(client: TestClient, auth: dict) -> None:
    response = client.get("/api/v1/portfolio/equity-history?period=10Y", headers=auth)
    assert response.status_code == 422


def test_broker_outage_returns_502_without_leaking_details(
    client: TestClient, auth: dict, broker: FakeBroker
) -> None:
    broker.fail = True
    response = client.get("/api/v1/account", headers=auth)
    assert response.status_code == 502
    assert response.json()["code"] == "broker_error"
    assert "simulated" not in response.text


def test_missing_keys_return_503_with_setup_hint(unconfigured_client: TestClient) -> None:
    unconfigured_client.post(
        "/api/v1/auth/register",
        json={"email": "k@example.com", "password": "correct-horse-battery"},
    )
    token = unconfigured_client.post(
        "/api/v1/auth/login", json={"email": "k@example.com", "password": "correct-horse-battery"}
    ).json()["access_token"]
    response = unconfigured_client.get(
        "/api/v1/account", headers={"Authorization": f"Bearer {token}"}
    )
    assert response.status_code == 503
    assert response.json()["code"] == "broker_not_configured"


def test_health_reports_broker_state(unconfigured_client: TestClient) -> None:
    assert unconfigured_client.get("/api/v1/health").json()["broker"] == "not_configured"


def test_there_is_no_order_placing_endpoint(client: TestClient) -> None:
    paths = client.get("/api/v1/openapi.json").json()["paths"]
    for path, methods in paths.items():
        if "order" in path:
            assert set(methods) == {"get"}, path
