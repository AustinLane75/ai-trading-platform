"""Scripted headlines for tests. Never calls the network."""

from datetime import UTC, datetime, timedelta

from app.modules.broker.client import BrokerError
from app.modules.news.client import NewsItemIn


class FakeNews:
    def __init__(self, now: datetime | None = None) -> None:
        self.now = now or datetime.now(UTC)
        self.calls: list[list[str]] = []
        self.fail = False

    def get_news(self, symbols: list[str], start: datetime, limit: int) -> list[NewsItemIn]:
        self.calls.append(symbols)
        if self.fail:
            raise BrokerError("simulated news outage")
        items = [
            NewsItemIn(
                id=int.from_bytes(symbol.encode()) * 10 + i,  # stable per symbol
                headline=f"{symbol} headline {i}",
                summary=f"Summary of {symbol} story {i}.",
                source="benzinga",
                url=f"https://example.com/{symbol}/{i}",
                symbols=[symbol],
                created_at=self.now - timedelta(hours=3 * i + 1 + n),
            )
            for n, symbol in enumerate(symbols)
            for i in range(2)
        ]
        items = [n for n in items if n.created_at >= start]
        items.sort(key=lambda n: n.created_at, reverse=True)
        return items[:limit]
