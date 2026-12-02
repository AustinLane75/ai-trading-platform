"""Application settings, loaded from environment variables (and a .env file locally).

Every setting has a safe local default except secrets, which must be provided.
"""

from functools import lru_cache
from typing import Literal

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    app_name: str = "AI Trading Platform"
    environment: Literal["development", "test", "production"] = "development"
    log_level: str = "INFO"

    # Paper trading is the only mode this version supports. The type only allows
    # "paper", so setting TRADING_MODE=live makes the app refuse to start.
    trading_mode: Literal["paper"] = "paper"

    database_url: str = "postgresql+psycopg://trading:trading@localhost:5432/trading"

    # Used to sign access tokens. Must be long and random; see .env.example.
    jwt_secret: str = Field(min_length=32)
    jwt_algorithm: str = "HS256"
    access_token_minutes: int = 15
    refresh_token_days: int = 7

    # Single-user MVP: turn this off once your account exists.
    allow_registration: bool = True

    # Comma-separated list of browser origins allowed to call the API.
    cors_origins: str = "http://localhost:5173"

    @field_validator("jwt_secret")
    @classmethod
    def reject_placeholder_secret(cls, value: str) -> str:
        if value.startswith("change-me"):
            raise ValueError("JWT_SECRET is still the placeholder; generate a real one")
        return value

    @property
    def cors_origin_list(self) -> list[str]:
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()  # type: ignore[call-arg]  # values come from the environment
