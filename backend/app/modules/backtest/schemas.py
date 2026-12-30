import uuid
from datetime import date, datetime

from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.modules.scorecard.schemas import ReportCard
from app.modules.strategies.schemas import StrategyConfig

EARLIEST = date(2016, 1, 1)  # Alpaca's free plan has daily history from 2016


class BacktestRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    strategy_id: uuid.UUID | None = Field(None, description="Use a saved strategy's current rules")
    config: StrategyConfig | None = Field(None, description="Or test rules that aren't saved")
    name: str | None = Field(
        None, min_length=1, max_length=120, description="Label for a run of unsaved rules"
    )
    start: date = Field(description="First trading day")
    end: date = Field(description="Last trading day")
    initial_cash: float = Field(100_000, ge=1_000, le=10_000_000)
    slippage_bps: float = Field(5, ge=0, le=100, description="Cost per fill, 5 = 0.05%")
    commission_per_share: float = Field(0, ge=0, le=0.05)

    @model_validator(mode="after")
    def _check(self) -> "BacktestRequest":
        if (self.strategy_id is None) == (self.config is None):
            raise ValueError("Give either strategy_id or config")
        if self.start < EARLIEST:
            raise ValueError(f"Start can't be before {EARLIEST.isoformat()}")
        if self.end > date.today():
            raise ValueError("End can't be in the future")
        if (self.end - self.start).days < 365:
            raise ValueError("Use at least one year so the three test periods mean something")
        return self


class Metrics(BaseModel):
    total_return: float | None
    cagr: float | None
    max_drawdown: float | None
    volatility: float | None
    sharpe: float | None
    trades: int | None = None
    open_at_end: int | None = None
    win_rate: float | None = None
    avg_win: float | None = None
    avg_loss: float | None = None
    profit_factor: float | None = None
    avg_holding_days: float | None = None
    time_invested: float | None = None


class Segment(BaseModel):
    name: str  # full | train | validation | test
    label: str
    start: date
    end: date
    strategy: Metrics
    benchmark: Metrics
    signals: int
    rejected: dict[str, int]


class EquityPoint(BaseModel):
    date: date
    strategy: float
    benchmark: float | None


class TradeOut(BaseModel):
    symbol: str
    qty: int
    entry_date: date
    entry_price: float
    exit_date: date
    exit_price: float
    exit_reason: str
    held_days: int
    pnl: float
    return_pct: float
    open_at_end: bool


class BacktestResults(BaseModel):
    segments: list[Segment]
    equity: list[EquityPoint]
    trades: list[TradeOut]
    symbols: list[str]
    symbols_without_data: list[str]
    first_bar: date | None
    last_bar: date | None
    benchmark_symbol: str
    notes: list[str]


class BacktestSummary(BaseModel):
    id: uuid.UUID
    name: str
    strategy_id: uuid.UUID | None
    start: date
    end: date
    total_return: float | None
    benchmark_return: float | None
    grade: str | None = None
    created_at: datetime


class BacktestOut(BaseModel):
    id: uuid.UUID
    name: str
    strategy_id: uuid.UUID | None
    config: StrategyConfig
    params: dict
    results: BacktestResults
    report_card: ReportCard | None = None
    created_at: datetime
