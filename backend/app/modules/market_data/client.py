"""Where price bars come from. `AlpacaMarketData` is real; tests use a fake."""

from dataclasses import dataclass
from datetime import datetime
from functools import lru_cache
from typing import Protocol

from alpaca.data.enums import Adjustment, DataFeed
from alpaca.data.historical import StockHistoricalDataClient
from alpaca.data.requests import StockBarsRequest
from alpaca.data.timeframe import TimeFrame

from app.core.config import get_settings
from app.modules.broker.client import BrokerError, BrokerNotConfiguredError


@dataclass(frozen=True)
class BarIn:
    ts: datetime
    open: float
    high: float
    low: float
    close: float
    volume: int


class MarketDataClient(Protocol):
    feed: str

    def get_daily_bars(
        self, symbols: list[str], start: datetime, end: datetime
    ) -> dict[str, list[BarIn]]: ...


class AlpacaMarketData:
    def __init__(self, api_key: str, secret_key: str, feed: str) -> None:
        self._client = StockHistoricalDataClient(api_key, secret_key)
        self.feed = feed

    def get_daily_bars(
        self, symbols: list[str], start: datetime, end: datetime
    ) -> dict[str, list[BarIn]]:
        # One request covers every symbol; the SDK follows pagination for us.
        # Adjustment.ALL = prices adjusted for splits and dividends, which is what
        # indicators and backtests need.
        request = StockBarsRequest(
            symbol_or_symbols=symbols,
            timeframe=TimeFrame.Day,
            start=start,
            end=end,
            feed=DataFeed(self.feed),
            adjustment=Adjustment.ALL,
        )
        try:
            barset = self._client.get_stock_bars(request)
        except Exception as exc:
            raise BrokerError(f"Market data request failed: {exc}") from exc
        return {
            symbol: [
                BarIn(
                    ts=b.timestamp,
                    open=float(b.open),
                    high=float(b.high),
                    low=float(b.low),
                    close=float(b.close),
                    volume=int(b.volume),
                )
                for b in bars
            ]
            for symbol, bars in barset.data.items()
        }


@lru_cache
def _alpaca_market_data(api_key: str, secret_key: str, feed: str) -> AlpacaMarketData:
    return AlpacaMarketData(api_key, secret_key, feed)


def get_market_data() -> MarketDataClient:
    """FastAPI dependency. Tests replace it with a fake."""
    settings = get_settings()
    if not settings.alpaca_configured:
        raise BrokerNotConfiguredError
    assert settings.alpaca_api_key and settings.alpaca_secret_key  # noqa: S101 - narrowed above
    return _alpaca_market_data(
        settings.alpaca_api_key.get_secret_value(),
        settings.alpaca_secret_key.get_secret_value(),
        settings.alpaca_data_feed,
    )
