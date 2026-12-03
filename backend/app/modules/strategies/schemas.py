"""Strategy configuration: the rules a strategy trades by, as validated data.

A config is plain data (no code), so it can be stored, versioned, shown to the
user, edited, and later produced by the AI strategy builder. Every field has
limits; a config outside them is rejected before it can be saved or activated.
"""

import uuid
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

# How far back the "lower closes in a row" rule looks for its run of down days. The
# run can end a few days before the signal, so it combines with "MACD turning up".
DOWN_RUN_WINDOW = 10


class TrendPullbackConfig(BaseModel):
    """Buy short dips inside long-term uptrends; exit on strength, trend break or time."""

    model_config = ConfigDict(extra="forbid")

    template: Literal["trend_pullback"] = "trend_pullback"

    # Trend filter
    sma_fast: int = Field(50, ge=5, le=200, description="Fast moving average, in days")
    sma_slow: int = Field(200, ge=20, le=400, description="Slow moving average, in days")
    # Entry
    rsi_period: int = Field(14, ge=2, le=50)
    rsi_entry_max: float = Field(40, ge=5, le=60, description="Buy only when RSI is below this")
    require_macd_rising: bool = Field(True, description="MACD histogram must be rising")
    min_down_days: int = Field(
        0,
        ge=0,
        le=10,
        description=(
            "Require a run of at least this many lower closes in a row within the last "
            f"{DOWN_RUN_WINDOW} trading days (0 = off)"
        ),
    )
    # Exits
    rsi_exit: float = Field(70, ge=50, le=95, description="Sell when RSI rises above this")
    # Off by default: a pullback buy usually closes below the fast average, so this
    # rule would sell the very next day. The backtest in Phase 4 caught that.
    exit_below_sma_fast: bool = Field(False, description="Sell when price closes below fast MA")
    exit_below_sma_slow: bool = Field(True, description="Sell when the uptrend breaks")
    max_holding_days: int = Field(20, ge=1, le=250, description="Sell after this many trading days")
    stop_atr_multiple: float = Field(2.0, ge=0.5, le=10, description="Stop = entry - N x ATR(14)")
    # Sizing
    risk_per_trade_pct: float = Field(
        1.0, gt=0, le=2.0, description="Equity lost if the stop is hit, in percent"
    )
    max_positions: int = Field(
        5, ge=1, le=20, description="Most symbols this strategy holds at once"
    )

    @model_validator(mode="after")
    def fast_below_slow(self) -> "TrendPullbackConfig":
        if self.sma_fast >= self.sma_slow:
            raise ValueError("sma_fast must be shorter than sma_slow")
        if self.rsi_entry_max >= self.rsi_exit:
            raise ValueError("rsi_entry_max must be below rsi_exit")
        return self


StrategyConfig = TrendPullbackConfig
StrategyStatus = Literal["draft", "active", "paused", "retired"]


class StrategyCreate(BaseModel):
    name: str = Field(min_length=1, max_length=80)
    config: StrategyConfig = Field(default_factory=TrendPullbackConfig)
    # "ai" marks settings drafted by the Strategy Builder; kept on the version for the record.
    source: Literal["template", "ai"] = "template"


class StrategyUpdate(BaseModel):
    name: str | None = Field(None, min_length=1, max_length=80)
    config: StrategyConfig | None = None


class StrategyOut(BaseModel):
    id: uuid.UUID
    name: str
    status: StrategyStatus
    version: int
    config: StrategyConfig
    created_at: datetime
    updated_at: datetime
