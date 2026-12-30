"""Application settings, loaded from environment variables (and a .env file locally).

Every setting has a safe local default except secrets, which must be provided.
"""

from functools import lru_cache
from typing import Literal

from pydantic import Field, SecretStr, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    app_name: str = "LaneX"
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
    # Largest request body the API accepts, in bytes.
    max_request_bytes: int = 1_000_000
    # Send the sign-in cookie only over HTTPS. Empty = on in production, off locally
    # (some browsers drop Secure cookies on http://localhost).
    cookie_secure: bool | None = None
    # Who may see waitlist signups (comma-separated emails). Empty = the first account created.
    owner_emails: str = ""

    # Alpaca paper trading keys (free). Leave empty to run without a broker connection.
    alpaca_api_key: SecretStr | None = None
    alpaca_secret_key: SecretStr | None = None
    # "iex" is the free feed. "sip" (all exchanges) needs the paid Algo Trader Plus plan.
    alpaca_data_feed: Literal["iex", "sip"] = "iex"
    # Encrypts the Alpaca keys each user connects. Required in production; locally
    # it may be empty and is then derived from JWT_SECRET. Changing it means every
    # user has to reconnect their Alpaca account.
    broker_keys_secret: SecretStr | None = None

    # OpenAI (paid per request). Leave empty to run without AI features.
    openai_api_key: SecretStr | None = None
    openai_model: str = "gpt-6.2-sol"
    ai_daily_request_limit: int = Field(50, ge=0, le=1000)

    # Comma-separated list of browser origins allowed to call the API.
    cors_origins: str = "http://localhost:5173"

    @field_validator("jwt_secret")
    @classmethod
    def reject_placeholder_secret(cls, value: str) -> str:
        if value.startswith("change-me"):
            raise ValueError("JWT_SECRET is still the placeholder; generate a real one")
        return value

    @model_validator(mode="after")
    def production_needs_own_broker_key(self) -> "Settings":
        if self.environment == "production" and not (
            self.broker_keys_secret and len(self.broker_keys_secret.get_secret_value()) >= 32
        ):
            raise ValueError("BROKER_KEYS_SECRET (32+ characters) is required in production")
        return self

    @property
    def alpaca_configured(self) -> bool:
        return bool(
            self.alpaca_api_key
            and self.alpaca_api_key.get_secret_value()
            and self.alpaca_secret_key
            and self.alpaca_secret_key.get_secret_value()
        )

    @property
    def openai_configured(self) -> bool:
        return bool(self.openai_api_key and self.openai_api_key.get_secret_value())

    @property
    def secure_cookies(self) -> bool:
        if self.cookie_secure is not None:
            return self.cookie_secure
        return self.environment == "production"

    @property
    def cors_origin_list(self) -> list[str]:
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()  # type: ignore[call-arg]  # values come from the environment
