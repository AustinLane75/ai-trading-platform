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

from collections.abc import Iterator  # noqa: E402
from pathlib import Path  # noqa: E402

import pytest  # noqa: E402
from alembic import command  # noqa: E402
from alembic.config import Config  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402
from sqlalchemy import text  # noqa: E402

from app.core.db import engine  # noqa: E402
from app.main import app  # noqa: E402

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
    yield
    with engine.begin() as conn:
        conn.execute(text("TRUNCATE users, refresh_tokens CASCADE"))


@pytest.fixture
def client() -> TestClient:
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
