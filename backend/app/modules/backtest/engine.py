"""Replay a strategy over history, the same way live trading would have run it.

Timing matches the live worker exactly:
- After each close, the rules look at that day's bar and earlier ones only.
- Signals become orders at the NEXT day's open, plus slippage and commission.
- A stop-loss sits at entry minus N x ATR from the moment the entry fills. If a
  day's low touches it, it fills at the stop, or at the open if the price gapped
  below it overnight.
- Every buy goes through the same risk engine (`check_order`) as live orders.

Nothing here reads the database or the network: bars in, results out.
"""

import math
from dataclasses import dataclass, field
from datetime import date

import pandas as pd

from app.modules.engine import rules
from app.modules.risk.engine import OrderIntent, RiskContext, RiskLimits, check_order
from app.modules.strategies.schemas import StrategyConfig


@dataclass(frozen=True)
class Costs:
    slippage_bps: float = 5.0  # paid on every fill, in basis points (5 = 0.05%)
    commission_per_share: float = 0.0  # Alpaca charges none for US stocks; editable


@dataclass
class Trade:
    symbol: str
    qty: int
    entry_date: date
    entry_price: float
    exit_date: date
    exit_price: float
    exit_reason: str
    held_days: int
    pnl: float  # after slippage and commission
    return_pct: float
    open_at_end: bool = False


@dataclass
class _Position:
    qty: int
    entry_date: date
    entry_price: float
    stop: float
    commission_in: float
    held: int = 0


@dataclass
class SimResult:
    equity: pd.Series  # trading day -> account value at the close
    invested: pd.Series  # trading day -> market value of positions at the close
    trades: list[Trade] = field(default_factory=list)
    signals: int = 0
    rejected: dict[str, int] = field(default_factory=dict)  # risk reason -> count


def _day(ts: object) -> date:
    stamp = pd.Timestamp(ts)
    if stamp.tzinfo is not None:
        stamp = stamp.tz_convert("America/New_York")
    return stamp.date()


def _by_day(frame: pd.DataFrame) -> pd.DataFrame:
    out = frame.copy()
    out.index = [_day(ts) for ts in frame.index]
    return out


def simulate(
    config: StrategyConfig,
    bars: dict[str, pd.DataFrame],
    start: date,
    end: date,
    initial_cash: float,
    limits: RiskLimits,
    costs: Costs,
) -> SimResult:
    slip = costs.slippage_bps / 10_000
    frames = {s: _by_day(b) for s, b in bars.items() if not b.empty}
    # Indicators use all history, including bars before `start` (warm-up). Each
    # row only depends on earlier rows, so this cannot leak the future.
    indicators = {s: rules.indicator_frame(config, f) for s, f in frames.items()}
    can_enter = {s: rules.entry_mask(config, ind) for s, ind in indicators.items()}
    must_exit = {s: rules.exit_mask(config, ind) for s, ind in indicators.items()}
    rows = {s: {d: i for i, d in enumerate(f.index)} for s, f in frames.items()}
    # Plain lists are much faster to index than DataFrame rows in this daily loop.
    opens = {s: f["open"].astype(float).to_list() for s, f in frames.items()}
    lows = {s: f["low"].astype(float).to_list() for s, f in frames.items()}
    closes = {s: f["close"].astype(float).to_list() for s, f in frames.items()}
    calendar = sorted({d for f in frames.values() for d in f.index if start <= d <= end})

    cash = initial_cash
    positions: dict[str, _Position] = {}
    last_close: dict[str, float] = {}
    pending_buys: list[rules.Signal] = []
    pending_sells: dict[str, str] = {}
    result = SimResult(equity=pd.Series(dtype=float), invested=pd.Series(dtype=float))
    equity_series: dict[date, float] = {}
    invested_series: dict[date, float] = {}
    prev_equity = initial_cash

    def bar(symbol: str, day: date) -> int | None:
        """Row number of the symbol's bar on that day, or None if it didn't trade."""
        return rows.get(symbol, {}).get(day)

    def close_trade(symbol: str, day: date, price: float, reason: str, at_end=False) -> None:
        nonlocal cash
        p = positions.pop(symbol)
        commission = p.qty * costs.commission_per_share
        cash += p.qty * price - commission
        cost = p.qty * p.entry_price + p.commission_in
        pnl = p.qty * price - commission - cost
        result.trades.append(
            Trade(
                symbol=symbol,
                qty=p.qty,
                entry_date=p.entry_date,
                entry_price=round(p.entry_price, 4),
                exit_date=day,
                exit_price=round(price, 4),
                exit_reason=reason,
                held_days=p.held,
                pnl=round(pnl, 2),
                return_pct=round(pnl / cost, 6) if cost else 0.0,
                open_at_end=at_end,
            )
        )

    for day in calendar:
        # 1. At the open: sells first (they free cash), then buys.
        for symbol, reason in list(pending_sells.items()):
            b = bar(symbol, day)
            if b is None or symbol not in positions:
                continue
            close_trade(symbol, day, opens[symbol][b] * (1 - slip), reason)
            del pending_sells[symbol]

        open_value = sum(
            p.qty * (opens[s][b] if (b := bar(s, day)) is not None else last_close[s])
            for s, p in positions.items()
        )
        equity_open = cash + open_value
        for signal in pending_buys:
            b = bar(signal.symbol, day)
            atr_value = signal.indicators.get("atr", 0.0)
            qty = rules.position_size(
                config, equity_open, signal.price, atr_value, limits.max_position_pct
            )
            ctx = RiskContext(
                equity=equity_open,
                last_equity=prev_equity,
                cash=cash,
                long_market_value=open_value,
                account_blocked=False,
                market_open=True,
                asset_tradable=b is not None,
                open_positions=len(positions),
                strategy_open_positions=len(positions),
                strategy_max_positions=config.max_positions,
                already_holding_or_ordered=signal.symbol in positions,
            )
            check = check_order(OrderIntent(signal.symbol, "buy", qty, signal.price), ctx, limits)
            if not check.approved:
                for reason in check.reasons:
                    key = _reason_key(reason)
                    result.rejected[key] = result.rejected.get(key, 0) + 1
                continue
            assert b is not None  # noqa: S101 - asset_tradable checked it
            fill = opens[signal.symbol][b] * (1 + slip)
            # The open can be higher than yesterday's close: never spend cash we lack.
            qty = min(qty, int(cash // (fill + costs.commission_per_share)))
            if qty < 1:
                result.rejected["Not enough cash at the open"] = (
                    result.rejected.get("Not enough cash at the open", 0) + 1
                )
                continue
            commission = qty * costs.commission_per_share
            cash -= qty * fill + commission
            open_value += qty * opens[signal.symbol][b]
            positions[signal.symbol] = _Position(
                qty=qty,
                entry_date=day,
                entry_price=fill,
                stop=rules.stop_price(config, fill, atr_value),
                commission_in=commission,
            )
        pending_buys = []

        # 2. During the day: stop-losses, including on the day of entry.
        for symbol, p in list(positions.items()):
            b = bar(symbol, day)
            if b is not None and lows[symbol][b] <= p.stop:
                fill = min(opens[symbol][b], p.stop) * (1 - slip)
                close_trade(symbol, day, fill, f"Stop-loss at {p.stop:.2f}")
                pending_sells.pop(symbol, None)

        # 3. At the close: mark to market, then run the rules for tomorrow.
        for symbol in frames:
            b = bar(symbol, day)
            if b is not None:
                last_close[symbol] = closes[symbol][b]
        invested = sum(p.qty * last_close[s] for s, p in positions.items())
        equity_series[day] = cash + invested
        invested_series[day] = invested
        prev_equity = cash + invested

        for symbol, p in positions.items():
            if bar(symbol, day) is None:
                continue
            if day > p.entry_date:
                p.held += 1
            i = rows[symbol][day]
            if not must_exit[symbol][i] and p.held < config.max_holding_days:
                continue
            signal = rules.exit_at(config, symbol, indicators[symbol], i, p.held)
            if signal:
                pending_sells[symbol] = "; ".join(signal.reasons)
        for symbol in sorted(frames):
            i = bar(symbol, day)
            if i is None or symbol in positions or not can_enter[symbol][i]:
                continue
            signal = rules.entry_at(config, symbol, indicators[symbol], i)
            if signal:
                pending_buys.append(signal)
                result.signals += 1

    # Positions still open at the end are valued at the last close, and flagged.
    if calendar:
        for symbol in list(positions):
            close_trade(symbol, calendar[-1], last_close[symbol], "Still open at end", True)

    result.equity = pd.Series(equity_series, dtype=float)
    result.invested = pd.Series(invested_series, dtype=float)
    return result


def _reason_key(reason: str) -> str:
    """Group risk messages by rule, dropping the numbers that vary per order."""
    for key in (
        "Kill switch",
        "Daily loss",
        "Position $",
        "Total exposure",
        "exceeds cash",
        "open positions",
        "Strategy already has",
        "Strategy already holds",
        "not tradable",
        "Quantity is below",
    ):
        if key in reason:
            return {
                "Position $": "Position size limit",
                "exceeds cash": "Not enough cash",
                "open positions": "Account position limit",
                "Strategy already has": "Strategy position limit",
                "Strategy already holds": "Already holding",
                "not tradable": "No price that day",
                "Quantity is below": "Too small for one share",
                "Total exposure": "Exposure limit",
                "Daily loss": "Daily loss limit",
            }.get(key, key)
    return reason


def buy_and_hold(
    bars: pd.DataFrame, start: date, end: date, initial_cash: float, costs: Costs
) -> pd.Series:
    """The benchmark: buy at the first open in the window, hold to the end."""
    frame = _by_day(bars)
    frame = frame[(frame.index >= start) & (frame.index <= end)]
    if frame.empty:
        return pd.Series(dtype=float)
    fill = float(frame.iloc[0].open) * (1 + costs.slippage_bps / 10_000)
    qty = math.floor(initial_cash / (fill + costs.commission_per_share))
    cash = initial_cash - qty * (fill + costs.commission_per_share)
    return pd.Series({d: cash + qty * float(c) for d, c in frame["close"].items()}, dtype=float)
