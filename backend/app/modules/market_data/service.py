"""Download daily bars into the database and read them back with indicators."""

import logging
import math
from datetime import UTC, datetime, timedelta

import pandas as pd
from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app.modules.market_data.client import MarketDataClient
from app.modules.market_data.indicators import add_indicators
from app.modules.market_data.models import Bar
from app.modules.market_data.schemas import BarOut, SymbolSummary, SyncResult

log = logging.getLogger(__name__)

DAILY = "1Day"
# About 2 years of trading days: enough for a 200-day average plus a chart.
SYNC_LOOKBACK = timedelta(days=730)
# The free data plan can't return the latest 15 minutes of history.
FREE_PLAN_DELAY = timedelta(minutes=20)


def sync_daily_bars(
    db: Session,
    client: MarketDataClient,
    symbols: list[str],
    now: datetime | None = None,
    start: datetime | None = None,
) -> SyncResult:
    """Fetch daily bars for `symbols` (the last ~2 years, or from `start`) and upsert them.

    We re-download the whole window each time instead of only new days, because
    split- and dividend-adjusted prices change after a corporate action.
    """
    symbols = sorted({s.upper() for s in symbols})
    if not symbols:
        return SyncResult(symbols=0, bars_written=0, missing=[])
    now = now or datetime.now(UTC)
    data = client.get_daily_bars(
        symbols, start=start or now - SYNC_LOOKBACK, end=now - FREE_PLAN_DELAY
    )

    rows = [
        {
            "symbol": symbol,
            "timeframe": DAILY,
            "ts": bar.ts,
            "open": bar.open,
            "high": bar.high,
            "low": bar.low,
            "close": bar.close,
            "volume": bar.volume,
            "feed": client.feed,
        }
        for symbol, bars in data.items()
        for bar in bars
    ]
    for start in range(0, len(rows), 1000):
        stmt = insert(Bar).values(rows[start : start + 1000])
        stmt = stmt.on_conflict_do_update(
            index_elements=[Bar.symbol, Bar.timeframe, Bar.ts],
            set_={c: stmt.excluded[c] for c in ("open", "high", "low", "close", "volume", "feed")},
        )
        db.execute(stmt)
    db.commit()

    missing = [s for s in symbols if not data.get(s)]
    log.info("Synced %d bars for %d symbols (missing: %s)", len(rows), len(symbols), missing)
    return SyncResult(symbols=len(symbols), bars_written=len(rows), missing=missing)


def load_bars(db: Session, symbol: str) -> pd.DataFrame:
    """All cached daily bars for one symbol, oldest first, indexed by timestamp."""
    rows = db.execute(
        select(Bar.ts, Bar.open, Bar.high, Bar.low, Bar.close, Bar.volume)
        .where(Bar.symbol == symbol.upper(), Bar.timeframe == DAILY)
        .order_by(Bar.ts)
    ).all()
    frame = pd.DataFrame(rows, columns=["ts", "open", "high", "low", "close", "volume"])
    for column in ("open", "high", "low", "close"):
        frame[column] = frame[column].astype(float)
    return frame.set_index("ts")


def _num(value: object) -> float | None:
    if value is None:
        return None
    number = float(value)  # type: ignore[arg-type]
    return None if math.isnan(number) else number


def bars_with_indicators(db: Session, symbol: str, limit: int) -> list[BarOut]:
    frame = load_bars(db, symbol)
    if frame.empty:
        return []
    frame = add_indicators(frame).tail(limit)
    return [
        BarOut(
            ts=ts,
            open=row.open,
            high=row.high,
            low=row.low,
            close=row.close,
            volume=int(row.volume),
            sma_50=_num(row.sma_50),
            sma_200=_num(row.sma_200),
            ema_20=_num(row.ema_20),
            rsi_14=_num(row.rsi_14),
            macd=_num(row.macd),
            macd_signal=_num(row.macd_signal),
            macd_hist=_num(row.macd_hist),
            atr_14=_num(row.atr_14),
        )
        for ts, row in frame.iterrows()
    ]


def summarize(db: Session, symbols: list[str]) -> list[SymbolSummary]:
    """Latest close, daily change and key indicators for each symbol."""
    summaries = []
    for symbol in symbols:
        frame = load_bars(db, symbol)
        if frame.empty:
            summaries.append(
                SymbolSummary(
                    symbol=symbol,
                    as_of=None,
                    last_close=None,
                    change_pct=None,
                    sma_50=None,
                    sma_200=None,
                    rsi_14=None,
                    macd_hist=None,
                    atr_14=None,
                    above_sma_200=None,
                )
            )
            continue
        frame = add_indicators(frame)
        last = frame.iloc[-1]
        previous_close = frame["close"].iloc[-2] if len(frame) > 1 else None
        sma_200 = _num(last.sma_200)
        summaries.append(
            SymbolSummary(
                symbol=symbol,
                as_of=frame.index[-1],
                last_close=float(last.close),
                change_pct=(last.close / previous_close - 1) if previous_close else None,
                sma_50=_num(last.sma_50),
                sma_200=sma_200,
                rsi_14=_num(last.rsi_14),
                macd_hist=_num(last.macd_hist),
                atr_14=_num(last.atr_14),
                above_sma_200=(last.close > sma_200) if sma_200 is not None else None,
            )
        )
    return summaries
