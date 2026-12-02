"""Deterministic fake market data for tests: a gentle uptrend with a weekly wiggle."""

from datetime import UTC, datetime, timedelta

from app.modules.market_data.client import BarIn


class FakeMarketData:
    feed = "iex"

    def __init__(self, unknown: frozenset[str] = frozenset({"ZZZZ"})) -> None:
        self.unknown = unknown
        self.calls: list[list[str]] = []

    def get_daily_bars(
        self, symbols: list[str], start: datetime, end: datetime
    ) -> dict[str, list[BarIn]]:
        self.calls.append(symbols)
        first = datetime(2025, 1, 2, 5, tzinfo=UTC)
        out: dict[str, list[BarIn]] = {}
        for symbol in symbols:
            if symbol in self.unknown:
                continue
            bars = []
            for i in range(300):
                close = 100 + i * 0.5 + (2 if i % 5 == 0 else 0)
                bars.append(
                    BarIn(
                        ts=first + timedelta(days=i),
                        open=close - 0.5,
                        high=close + 1,
                        low=close - 1,
                        close=close,
                        volume=1_000_000 + i,
                    )
                )
            out[symbol] = bars
        return out
