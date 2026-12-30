"""Test setup.

Tests run against a real PostgreSQL database (TEST_DATABASE_URL), built with the
same Alembic migrations as production, so a broken migration fails the tests.
Every test starts with empty tables.
"""

import os

# Settings must exist before the app is imported.
os.environ["DATABASE_URL"] = os.environ.get(
    "TEST_DATABASE_URL", "postgresql+psycopg://trading:trading@localhost:5432/trading_test"
)
os.environ.setdefault("JWT_SECRET", "test-secret-that-is-long-enough-for-hs256-signing")
os.environ["ENVIRONMENT"] = "test"
os.environ["ALLOW_REGISTRATION"] = "true"
# Tests never talk to the real Alpaca...
os.environ["ALPACA_API_KEY"] = ""
os.environ["ALPACA_SECRET_KEY"] = ""
# ...or the real OpenAI: a test run must never cost money.
os.environ["OPENAI_API_KEY"] = ""

from collections.abc import Iterator  # noqa: E402
from pathlib import Path  # noqa: E402

import pytest  # noqa: E402
from alembic import command  # noqa: E402
from alembic.config import Config  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402
from sqlalchemy import text  # noqa: E402
from sqlalchemy.orm import Session  # noqa: E402

from app.api.deps import get_optional_broker, get_optional_market_data  # noqa: E402
from app.core.db import SessionLocal, engine  # noqa: E402
from app.core.ratelimit import reset_all  # noqa: E402
from app.main import app  # noqa: E402
from app.modules.ai.client import get_ai_client  # noqa: E402
from app.modules.ai.fake import FakeAI  # noqa: E402
from app.modules.broker.client import get_broker  # noqa: E402
from app.modules.broker.fake import FakeBroker  # noqa: E402
from app.modules.market_data.client import get_market_data  # noqa: E402
from app.modules.market_data.fake import FakeMarketData  # noqa: E402
from app.modules.news.client import get_news_client, get_optional_news_client  # noqa: E402
from app.modules.news.fake import FakeNews  # noqa: E402

BACKEND_DIR = Path(__file__).resolve().parents[1]


@pytest.fixture(scope="session", autouse=True)
def migrated_database() -> Iterator[None]:
    config = Config(str(BACKEND_DIR / "alembic.ini"))
    config.set_main_option("script_location", str(BACKEND_DIR / "migrations"))
    command.downgrade(config, "base")
    command.upgrade(config, "head")
    yield


@pytest.fixture(autouse=True)
def clean_tables() -> Iterator[None]:
    reset_all()
    yield
    with engine.begin() as conn:
        conn.execute(
            text(
                "TRUNCATE users, refresh_tokens, watchlists, watchlist_symbols, bars, "
                "news_articles, waitlist_signups, security_events CASCADE"
            )
        )


@pytest.fixture
def db() -> Iterator[Session]:
    with SessionLocal() as session:
        yield session


@pytest.fixture
def broker() -> FakeBroker:
    return FakeBroker()


@pytest.fixture
def ai() -> FakeAI:
    return FakeAI()


@pytest.fixture
def market_data() -> FakeMarketData:
    return FakeMarketData()


@pytest.fixture
def news() -> FakeNews:
    return FakeNews()


@pytest.fixture
def client(
    broker: FakeBroker, market_data: FakeMarketData, ai: FakeAI, news: FakeNews
) -> Iterator[TestClient]:
    app.dependency_overrides[get_broker] = lambda: broker
    app.dependency_overrides[get_optional_broker] = lambda: broker
    app.dependency_overrides[get_market_data] = lambda: market_data
    app.dependency_overrides[get_optional_market_data] = lambda: market_data
    app.dependency_overrides[get_ai_client] = lambda: ai
    app.dependency_overrides[get_news_client] = lambda: news
    app.dependency_overrides[get_optional_news_client] = lambda: news
    yield TestClient(app)
    app.dependency_overrides.clear()


@pytest.fixture
def unconfigured_client() -> TestClient:
    """A client using the real dependencies, with no Alpaca keys set."""
    return TestClient(app)


PASSWORD = "correct-horse-battery"


@pytest.fixture
def registered_user(client: TestClient) -> dict[str, str]:
    response = client.post(
        "/api/v1/auth/register", json={"email": "austin@example.com", "password": PASSWORD}
    )
    assert response.status_code == 201
    return {"email": "austin@example.com", "password": PASSWORD}


@pytest.fixture
def tokens(client: TestClient, registered_user: dict[str, str]) -> dict[str, str]:
    response = client.post("/api/v1/auth/login", json=registered_user)
    assert response.status_code == 200
    return response.json()


@pytest.fixture
def auth(tokens: dict[str, str]) -> dict[str, str]:
    return {"Authorization": f"Bearer {tokens['access_token']}"}
