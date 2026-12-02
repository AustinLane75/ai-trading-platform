import uuid
from datetime import date, datetime

from pydantic import BaseModel


class DecisionOut(BaseModel):
    id: uuid.UUID
    strategy_id: uuid.UUID
    strategy_name: str
    symbol: str
    action: str
    as_of: date
    price: float
    reasons: list[str]
    status: str
    qty: int | None
    risk_reasons: list[str]
    created_at: datetime
    executed_at: datetime | None


class StrategyPositionOut(BaseModel):
    id: uuid.UUID
    strategy_id: uuid.UUID
    symbol: str
    qty: int
    status: str
    entry_price: float | None
    entry_date: date | None
    stop_price: float | None
    exit_price: float | None
    exit_reason: str | None
    created_at: datetime
    closed_at: datetime | None


class PreviewSignal(BaseModel):
    symbol: str
    action: str
    as_of: date
    price: float
    reasons: list[str]


class PreviewResult(BaseModel):
    """A dry run: what the strategy would signal on the latest bars. Places nothing."""

    symbols_checked: int
    symbols_without_data: list[str]
    signals: list[PreviewSignal]
