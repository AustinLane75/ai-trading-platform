import pytest
from pydantic import ValidationError

from app.core.config import Settings

SECRET = "x" * 40


def test_live_trading_mode_is_rejected() -> None:
    with pytest.raises(ValidationError):
        Settings(jwt_secret=SECRET, trading_mode="live")  # type: ignore[arg-type]


def test_placeholder_jwt_secret_is_rejected() -> None:
    with pytest.raises(ValidationError):
        Settings(jwt_secret="change-me-" + "x" * 40)


def test_short_jwt_secret_is_rejected() -> None:
    with pytest.raises(ValidationError):
        Settings(jwt_secret="too-short")


def test_cors_origins_are_split() -> None:
    settings = Settings(jwt_secret=SECRET, cors_origins="http://a.test, http://b.test")
    assert settings.cors_origin_list == ["http://a.test", "http://b.test"]
