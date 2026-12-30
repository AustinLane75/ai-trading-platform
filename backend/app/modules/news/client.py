"""Where headlines come from. `AlpacaNews` is real (Alpaca's news API, included with
the free market data plan; Alpaca chooses the supplier); tests use a fake."""

from dataclasses import dataclass
from datetime import datetime
from functools import lru_cache
from typing import Protocol

from alpaca.data.historical.news import NewsClient as AlpacaNewsClient
from alpaca.data.requests import NewsRequest

from app.core.config import get_settings
from app.modules.broker.client import BrokerError, BrokerNotConfiguredError


@dataclass(frozen=True)
class NewsItemIn:
    id: int
    headline: str
    summary: str
    source: str
    url: str
    symbols: list[str]
    created_at: datetime


class NewsClient(Protocol):
    def get_news(self, symbols: list[str], start: datetime, limit: int) -> list[NewsItemIn]: ...


class AlpacaNews:
    def __init__(self, api_key: str, secret_key: str) -> None:
        self._client = AlpacaNewsClient(api_key, secret_key)

    def get_news(self, symbols: list[str], start: datetime, limit: int) -> list[NewsItemIn]:
        # Newest first. Content is left out: headline and summary are enough, and
        # full articles belong to the publisher.
        request = NewsRequest(
            symbols=",".join(symbols),
            start=start,
            limit=limit,
            sort="desc",
            include_content=False,
        )
        try:
            result = self._client.get_news(request)
        except Exception as exc:
            raise BrokerError(f"News request failed: {exc}") from exc
        return [
            NewsItemIn(
                id=int(n.id),
                headline=n.headline or "",
                summary=n.summary or "",
                source=n.source or "",
                url=n.url or "",
                symbols=list(n.symbols or []),
                created_at=n.created_at,
            )
            for n in result.data.get("news", [])
        ]


@lru_cache
def _alpaca_news(api_key: str, secret_key: str) -> AlpacaNews:
    return AlpacaNews(api_key, secret_key)


def get_news_client() -> NewsClient:
    """FastAPI dependency. Uses the same Alpaca keys as market data."""
    settings = get_settings()
    if not settings.alpaca_configured:
        raise BrokerNotConfiguredError
    assert settings.alpaca_api_key and settings.alpaca_secret_key  # noqa: S101 - narrowed above
    return _alpaca_news(
        settings.alpaca_api_key.get_secret_value(),
        settings.alpaca_secret_key.get_secret_value(),
    )


def get_optional_news_client() -> NewsClient | None:
    try:
        return get_news_client()
    except BrokerNotConfiguredError:
        return None
