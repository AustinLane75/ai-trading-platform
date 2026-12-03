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
from app.modules.strategies.schemas import DOWN_RUN_WINDOW, StrategyConfig


@dataclass(frozen=True)
class Signal:
    symbol: str
    action: str  # "buy" | "sell"
    as_of: datetime
    price: float
    reasons: list[str]
    indicators: dict[str, float] = field(default_factory=dict)


def indicator_frame(config: StrategyConfig, bars: pd.DataFrame) -> pd.DataFrame:
    """Every indicator the rules use, one row per bar. Each row only depends on that
    bar and earlier ones, so a backtest can compute this once for all history and
    get exactly what live trading would have seen on each day (tested)."""
    close = bars["close"]
    out = pd.DataFrame(index=bars.index)
    out["close"] = close
    out["sma_fast"] = sma(close, config.sma_fast)
    out["sma_slow"] = sma(close, config.sma_slow)
    out["rsi"] = rsi(close, config.rsi_period)
    out["macd_hist"] = macd(close)["macd_hist"]
    out["atr"] = atr(bars["high"], bars["low"], close, 14)
    out["down_run"] = down_run(close)
    return out


def down_run(close: pd.Series) -> pd.Series:
    """Longest run of lower closes in a row within the last DOWN_RUN_WINDOW bars,
    as of each bar. Only looks backward."""
    down = close < close.shift(1)
    streak = down.groupby((~down).cumsum()).cumsum()
    return streak.rolling(DOWN_RUN_WINDOW, min_periods=1).max().astype(float)


def _snapshot(row: pd.Series) -> dict[str, float]:
    return {k: round(float(v), 4) for k, v in row.items() if not math.isnan(float(v))}


def entry_mask(config: StrategyConfig, ind: pd.DataFrame) -> list[bool]:
    """entry_at for every bar at once (vectorized), so a backtest only builds full
    signals on the few days that qualify. Tested to agree with entry_at exactly."""
    prev_hist = ind["macd_hist"].shift(1)
    ok = (
        ind.notna().all(axis=1)
        & prev_hist.notna()
        & (ind["close"] > ind["sma_slow"])
        & (ind["sma_fast"] > ind["sma_slow"])
        & (ind["rsi"] < config.rsi_entry_max)
    )
    if config.require_macd_rising:
        ok &= ind["macd_hist"] > prev_hist
    if config.min_down_days:
        ok &= ind["down_run"] >= config.min_down_days
    mask = ok.to_list()
    for i in range(min(config.sma_slow, len(mask))):
        mask[i] = False
    return mask


def exit_mask(config: StrategyConfig, ind: pd.DataFrame) -> list[bool]:
    """Bars where an exit fires regardless of holding time (vectorized exit_at)."""
    ok = ind["rsi"] > config.rsi_exit
    if config.exit_below_sma_fast:
        ok |= ind["close"] < ind["sma_fast"]
    if config.exit_below_sma_slow:
        ok |= ind["close"] < ind["sma_slow"]
    return ok.fillna(False).to_list()


def entry_at(config: StrategyConfig, symbol: str, ind: pd.DataFrame, i: int) -> Signal | None:
    """A buy signal on bar i of a precomputed indicator frame, or None."""
    if i < config.sma_slow or i < 1:
        return None
    now, prev = ind.iloc[i], ind.iloc[i - 1]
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
    if config.min_down_days:
        checks.append(
            (
                now.down_run >= config.min_down_days,
                f"{int(now.down_run)} lower closes in a row within the last "
                f"{DOWN_RUN_WINDOW} days (needs {config.min_down_days})",
            )
        )
    if not all(passed for passed, _ in checks):
        return None
    return Signal(
        symbol=symbol,
        action="buy",
        as_of=ind.index[i],
        price=float(now.close),
        reasons=[reason for _, reason in checks],
        indicators=_snapshot(now),
    )


def exit_at(
    config: StrategyConfig, symbol: str, ind: pd.DataFrame, i: int, held_days: int
) -> Signal | None:
    """A sell signal on bar i for a position held `held_days` trading days, or None."""
    now = ind.iloc[i]
    reasons = []
    if not math.isnan(now.rsi) and now.rsi > config.rsi_exit:
        reasons.append(f"RSI {now.rsi:.1f} rose above {config.rsi_exit:g}")
    if config.exit_below_sma_fast and not math.isnan(now.sma_fast) and now.close < now.sma_fast:
        reasons.append(
            f"Close {now.close:.2f} fell below the {config.sma_fast}-day average {now.sma_fast:.2f}"
        )
    if config.exit_below_sma_slow and not math.isnan(now.sma_slow) and now.close < now.sma_slow:
        reasons.append(
            f"Close {now.close:.2f} fell below the {config.sma_slow}-day average "
            f"{now.sma_slow:.2f} (uptrend broken)"
        )
    if held_days >= config.max_holding_days:
        reasons.append(f"Held {held_days} trading days (limit {config.max_holding_days})")
    if not reasons:
        return None
    return Signal(
        symbol=symbol,
        action="sell",
        as_of=ind.index[i],
        price=float(now.close),
        reasons=reasons,
        indicators=_snapshot(now),
    )


def evaluate_entry(config: StrategyConfig, symbol: str, bars: pd.DataFrame) -> Signal | None:
    """A buy signal on the latest bar, or None. Needs at least sma_slow + 1 bars."""
    if len(bars) < config.sma_slow + 1:
        return None
    return entry_at(config, symbol, indicator_frame(config, bars), len(bars) - 1)


def evaluate_exit(
    config: StrategyConfig, symbol: str, bars: pd.DataFrame, held_days: int
) -> Signal | None:
    """A sell signal for a position held `held_days` trading days, or None."""
    return exit_at(config, symbol, indicator_frame(config, bars), len(bars) - 1, held_days)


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
