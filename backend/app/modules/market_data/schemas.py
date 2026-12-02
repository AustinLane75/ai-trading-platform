from datetime import datetime

from pydantic import BaseModel


class BarOut(BaseModel):
    ts: datetime
    open: float
    high: float
    low: float
    close: float
    volume: int
    sma_50: float | None
    sma_200: float | None
    ema_20: float | None
    rsi_14: float | None
    macd: float | None
    macd_signal: float | None
    macd_hist: float | None
    atr_14: float | None


class SymbolSummary(BaseModel):
    symbol: str
    as_of: datetime | None
    last_close: float | None
    change_pct: float | None
    sma_50: float | None
    sma_200: float | None
    rsi_14: float | None
    macd_hist: float | None
    atr_14: float | None
    above_sma_200: bool | None


class SyncResult(BaseModel):
    symbols: int
    bars_written: int
    missing: list[str]
