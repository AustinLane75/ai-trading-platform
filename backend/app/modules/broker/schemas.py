"""Broker data shapes used by the rest of the app.

These are our own types, not Alpaca's, so the rest of the code never depends on
the Alpaca SDK directly. Money is sent to the browser as numbers for display;
anything we store uses NUMERIC in PostgreSQL.
"""

from datetime import datetime
from typing import Literal

from pydantic import BaseModel


class Account(BaseModel):
    environment: Literal["paper"] = "paper"
    account_number: str = ""
    status: str
    currency: str
    equity: float
    last_equity: float
    cash: float
    buying_power: float
    long_market_value: float
    day_pl: float
    day_pl_pct: float
    trading_blocked: bool
    account_blocked: bool


class Position(BaseModel):
    symbol: str
    side: str
    qty: float
    avg_entry_price: float
    current_price: float
    market_value: float
    cost_basis: float
    unrealized_pl: float
    unrealized_pl_pct: float
    unrealized_intraday_pl: float
    change_today_pct: float


class Order(BaseModel):
    id: str
    client_order_id: str
    symbol: str
    side: str
    type: str
    status: str
    time_in_force: str
    qty: float | None
    notional: float | None
    filled_qty: float
    filled_avg_price: float | None
    limit_price: float | None
    stop_price: float | None
    created_at: datetime
    submitted_at: datetime | None
    filled_at: datetime | None


class EquityPoint(BaseModel):
    timestamp: datetime
    equity: float
    profit_loss: float
    profit_loss_pct: float


class EquityHistory(BaseModel):
    period: str
    timeframe: str
    base_value: float
    points: list[EquityPoint]


class Asset(BaseModel):
    symbol: str
    name: str
    exchange: str
    asset_class: str
    tradable: bool
    active: bool


class MarketClock(BaseModel):
    timestamp: datetime
    is_open: bool
    next_open: datetime
    next_close: datetime
