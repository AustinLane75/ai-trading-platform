"""Trading rules as pure functions: bars in, signal out.

Nothing here touches the database, the broker or the clock, so the exact same
code runs live (Phase 3) and in backtests (Phase 4). Every function only reads
the latest bar and earlier ones, never later ones.
"""

import math
from dataclasses import dataclass, field
from datetime import datetime

import pandas as pd

from app.modules.market_data.indicators import atr, macd, rsi, sma
from app.modules.strategies.schemas import StrategyConfig


@dataclass(frozen=True)
class Signal:
    symbol: str
    action: str  # "buy" | "sell"
    as_of: datetime
    price: float
    reasons: list[str]
    indicators: dict[str, float] = field(default_factory=dict)


def _indicators(config: StrategyConfig, bars: pd.DataFrame) -> pd.DataFrame:
    close = bars["close"]
    out = pd.DataFrame(index=bars.index)
    out["close"] = close
    out["sma_fast"] = sma(close, config.sma_fast)
    out["sma_slow"] = sma(close, config.sma_slow)
    out["rsi"] = rsi(close, config.rsi_period)
    out["macd_hist"] = macd(close)["macd_hist"]
    out["atr"] = atr(bars["high"], bars["low"], close, 14)
    return out


def _snapshot(row: pd.Series) -> dict[str, float]:
    return {k: round(float(v), 4) for k, v in row.items() if not math.isnan(float(v))}


def evaluate_entry(config: StrategyConfig, symbol: str, bars: pd.DataFrame) -> Signal | None:
    """A buy signal on the latest bar, or None. Needs at least sma_slow + 1 bars."""
    if len(bars) < config.sma_slow + 1:
        return None
    ind = _indicators(config, bars)
    now, prev = ind.iloc[-1], ind.iloc[-2]
    if now.isna().any() or math.isnan(prev["macd_hist"]):
        return None

    fast, slow = config.sma_fast, config.sma_slow
    checks = [
        (
            now.close > now.sma_slow,
            f"Close {now.close:.2f} is above the {slow}-day average {now.sma_slow:.2f}",
        ),
        (now.sma_fast > now.sma_slow, f"{fast}-day average is above the {slow}-day average"),
        (
            now.rsi < config.rsi_entry_max,
            f"RSI {now.rsi:.1f} is below {config.rsi_entry_max:g} (a pullback)",
        ),
    ]
    if config.require_macd_rising:
        checks.append(
            (now.macd_hist > prev.macd_hist, "MACD histogram is rising (momentum turning up)")
        )
    if not all(passed for passed, _ in checks):
        return None
    return Signal(
        symbol=symbol,
        action="buy",
        as_of=bars.index[-1],
        price=float(now.close),
        reasons=[reason for _, reason in checks],
        indicators=_snapshot(now),
    )


def evaluate_exit(
    config: StrategyConfig, symbol: str, bars: pd.DataFrame, held_days: int
) -> Signal | None:
    """A sell signal for a position held `held_days` trading days, or None."""
    ind = _indicators(config, bars)
    now = ind.iloc[-1]
    reasons = []
    if not math.isnan(now.rsi) and now.rsi > config.rsi_exit:
        reasons.append(f"RSI {now.rsi:.1f} rose above {config.rsi_exit:g}")
    if config.exit_below_sma_fast and not math.isnan(now.sma_fast) and now.close < now.sma_fast:
        reasons.append(
            f"Close {now.close:.2f} fell below the {config.sma_fast}-day average {now.sma_fast:.2f}"
        )
    if held_days >= config.max_holding_days:
        reasons.append(f"Held {held_days} trading days (limit {config.max_holding_days})")
    if not reasons:
        return None
    return Signal(
        symbol=symbol,
        action="sell",
        as_of=bars.index[-1],
        price=float(now.close),
        reasons=reasons,
        indicators=_snapshot(now),
    )


def stop_price(config: StrategyConfig, entry_price: float, atr_value: float) -> float:
    """Stop-loss price: entry minus N times the average daily range."""
    return round(max(entry_price - config.stop_atr_multiple * atr_value, 0.01), 2)


def position_size(
    config: StrategyConfig, equity: float, price: float, atr_value: float, max_position_pct: float
) -> int:
    """Whole shares so a stop-out loses about risk_per_trade_pct of equity,
    and the position stays under max_position_pct of equity."""
    if price <= 0 or atr_value <= 0 or equity <= 0:
        return 0
    risk_dollars = equity * config.risk_per_trade_pct / 100
    by_risk = risk_dollars / (config.stop_atr_multiple * atr_value)
    by_cap = equity * max_position_pct / 100 / price
    return max(int(math.floor(min(by_risk, by_cap))), 0)
