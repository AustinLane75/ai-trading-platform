"""Where price bars come from. `AlpacaMarketData` is real; tests use a fake."""

from dataclasses import dataclass
from datetime import datetime
from functools import lru_cache
from typing import Protocol

from alpaca.data.enums import Adjustment, DataFeed
from alpaca.data.historical import StockHistoricalDataClient
from alpaca.data.requests import StockBarsRequest
from alpaca.data.timeframe import TimeFrame

from app.modules.broker.client import BrokerError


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


@lru_cache(maxsize=512)
def _alpaca_market_data(api_key: str, secret_key: str, feed: str) -> AlpacaMarketData:
    return AlpacaMarketData(api_key, secret_key, feed)
