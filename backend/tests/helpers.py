"""Shared test data: bar series shaped to trigger (or not trigger) the strategy."""

import pandas as pd
from sqlalchemy.orm import Session

from app.modules.market_data.models import Bar


def bars_frame(closes: list[float], end: str = "2026-11-30") -> pd.DataFrame:
    """Daily bars ending the trading day before the fake broker's clock (Dec 1, 2026)."""
    # Alpaca stamps daily bars at midnight New York time (05:00 UTC in winter).
    idx = pd.date_range(end=end, periods=len(closes), freq="B", tz="UTC") + pd.Timedelta(hours=5)
    close = pd.Series(closes, index=idx, dtype=float)
    return pd.DataFrame(
        {"open": close - 0.3, "high": close + 1, "low": close - 1, "close": close, "volume": 1e6}
    )


def uptrend(n: int = 260) -> list[float]:
    return [100 + 0.5 * i for i in range(n)]


def pullback_closes() -> list[float]:
    """A long uptrend, a six-day dip, then two up days: a textbook entry."""
    closes = uptrend()
    for _ in range(6):
        closes.append(closes[-1] - 2.5)
    for _ in range(2):
        closes.append(closes[-1] + 0.8)
    return closes


def store_bars(db: Session, symbol: str, frame: pd.DataFrame) -> None:
    for ts, row in frame.iterrows():
        db.add(
            Bar(
                symbol=symbol,
                timeframe="1Day",
                ts=ts.to_pydatetime(),
                open=row.open,
                high=row.high,
                low=row.low,
                close=row.close,
                volume=int(row.volume),
                feed="iex",
            )
        )
    db.commit()
