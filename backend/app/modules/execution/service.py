"""Turns strategy signals into paper orders, safely.

The worker runs three steps:

1. evaluate(): after the close, run every strategy on the day's final bars and
   store each signal as a pending Decision. Places no orders.
2. execute(): while the market is open, send each pending decision through the
   risk engine and submit approved orders to Alpaca (paper).
3. reconcile(): read order status back from Alpaca. Record fills, place the
   stop-loss once an entry fills, and close positions when exits or stops fill.

Safety rules that hold everywhere in this file:
- An order row is committed before it is sent, with a deterministic
  client_order_id. If the process dies mid-send, reconcile() finds the order at
  Alpaca by that id instead of sending a second one.
- Buys need the risk engine's approval. Sells only reduce risk.
- Every query is scoped to one user.
"""

import logging
import time
import uuid
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

import pandas as pd
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.db import utcnow
from app.modules.audit.service import record
from app.modules.broker.client import BrokerClient, BrokerError
from app.modules.broker.schemas import Order
from app.modules.engine import rules
from app.modules.execution.models import ACTIVE_POSITION, Decision, StrategyPosition, TradeOrder
from app.modules.execution.schemas import PreviewResult, PreviewSignal
from app.modules.market_data.service import load_bars
from app.modules.risk import service as risk_service
from app.modules.risk.engine import OrderIntent, RiskContext, check_order
from app.modules.strategies.models import Strategy, StrategyVersion
from app.modules.strategies.schemas import StrategyConfig
from app.modules.strategies.service import config_of
from app.modules.watchlists.service import user_symbols

log = logging.getLogger("execution")

MARKET_TZ = ZoneInfo("America/New_York")
FINAL_STATUSES = {"filled", "canceled", "expired", "rejected", "replaced", "not_submitted"}
# A decision from Friday's close may still trade on Monday or after a holiday.
DECISION_TTL_DAYS = 4
# How long an order may be missing at Alpaca before we decide it was never sent.
SUBMIT_GRACE = timedelta(minutes=2)


@dataclass
class RunResult:
    created: int = 0
    submitted: int = 0
    rejected: int = 0
    skipped: int = 0
    expired: int = 0
    updated: int = 0
    notes: list[str] = field(default_factory=list)


# ---------------------------------------------------------------- evaluate


def _bar_date(ts: object) -> date:
    """The trading day of a bar. Alpaca stamps daily bars at midnight New York time."""
    stamp = pd.Timestamp(ts)
    if stamp.tzinfo is not None:
        stamp = stamp.tz_convert(MARKET_TZ)
    return stamp.date()


def held_days(bars: pd.DataFrame, entry_date: date | None) -> int:
    """Trading days since entry: bars dated after the entry day."""
    if entry_date is None:
        return 0
    return sum(1 for ts in bars.index if _bar_date(ts) > entry_date)


def _active_positions(db: Session, strategy_id: uuid.UUID) -> list[StrategyPosition]:
    return list(
        db.scalars(
            select(StrategyPosition).where(
                StrategyPosition.strategy_id == strategy_id,
                StrategyPosition.status.in_(ACTIVE_POSITION),
            )
        )
    )


def evaluate(db: Session) -> RunResult:
    """Store a pending decision for every signal on the latest bars. Safe to re-run."""
    result = RunResult()
    cache: dict[str, pd.DataFrame] = {}

    def bars_for(symbol: str) -> pd.DataFrame:
        if symbol not in cache:
            cache[symbol] = load_bars(db, symbol)
        return cache[symbol]

    strategies = db.scalars(select(Strategy).where(Strategy.status.in_(("active", "paused"))))
    for strategy in strategies:
        config = config_of(strategy)
        positions = {p.symbol: p for p in _active_positions(db, strategy.id)}
        # Paused strategies still manage exits for what they hold; only active ones buy.
        universe = user_symbols(db, strategy.user_id) if strategy.status == "active" else []
        for symbol in sorted(set(universe) | set(positions)):
            bars = bars_for(symbol)
            if bars.empty:
                continue
            position = positions.get(symbol)
            if position is None:
                signal = rules.evaluate_entry(config, symbol, bars)
            elif position.status == "open":
                signal = rules.evaluate_exit(
                    config, symbol, bars, held_days(bars, position.entry_date)
                )
            else:
                continue  # an order is already in flight
            if signal is None:
                continue
            as_of = _bar_date(signal.as_of)
            exists = db.scalar(
                select(Decision.id).where(
                    Decision.strategy_id == strategy.id,
                    Decision.symbol == symbol,
                    Decision.action == signal.action,
                    Decision.as_of == as_of,
                )
            )
            if exists:
                continue
            db.add(
                Decision(
                    user_id=strategy.user_id,
                    strategy_id=strategy.id,
                    strategy_version_id=strategy.current_version_id,
                    symbol=symbol,
                    action=signal.action,
                    as_of=as_of,
                    price=signal.price,
                    reasons=signal.reasons,
                    indicators=signal.indicators,
                    status="pending",
                )
            )
            result.created += 1
    db.commit()
    log.info("Evaluate: %d new decisions", result.created)
    return result


def preview(db: Session, user_id: uuid.UUID, config: StrategyConfig) -> PreviewResult:
    """What a strategy would buy on the latest bars. Writes nothing, places nothing."""
    symbols = user_symbols(db, user_id)
    signals, missing = [], []
    for symbol in symbols:
        bars = load_bars(db, symbol)
        if bars.empty:
            missing.append(symbol)
            continue
        signal = rules.evaluate_entry(config, symbol, bars)
        if signal:
            signals.append(
                PreviewSignal(
                    symbol=symbol,
                    action=signal.action,
                    as_of=_bar_date(signal.as_of),
                    price=signal.price,
                    reasons=signal.reasons,
                )
            )
    return PreviewResult(
        symbols_checked=len(symbols), symbols_without_data=missing, signals=signals
    )


# ---------------------------------------------------------------- orders


def _apply(order: TradeOrder, remote: Order) -> None:
    order.broker_order_id = remote.id
    order.status = remote.status
    order.filled_qty = int(remote.filled_qty or 0)
    order.filled_avg_price = remote.filled_avg_price
    order.filled_at = remote.filled_at


def _submit(broker: BrokerClient, order: TradeOrder) -> None:
    """Send an order that is already committed. Looks it up first, so it never sends twice."""
    remote = broker.get_order_by_client_id(order.client_order_id)
    if remote is None:
        if order.purpose == "stop":
            assert order.stop_price is not None  # noqa: S101
            remote = broker.submit_stop_order(
                order.symbol, order.qty, float(order.stop_price), order.client_order_id
            )
        else:
            remote = broker.submit_market_order(
                order.symbol, order.qty, order.side, order.client_order_id
            )
    _apply(order, remote)


def _new_order(
    db: Session,
    position: StrategyPosition,
    purpose: str,
    side: str,
    client_order_id: str,
    stop_price: float | None = None,
) -> TradeOrder:
    order = TradeOrder(
        user_id=position.user_id,
        position_id=position.id,
        client_order_id=client_order_id,
        purpose=purpose,
        symbol=position.symbol,
        side=side,
        qty=position.qty,
        stop_price=stop_price,
        status="new",
    )
    db.add(order)
    db.commit()  # recorded before it is sent
    return order


def _send(db: Session, broker: BrokerClient, order: TradeOrder) -> bool:
    try:
        _submit(broker, order)
    except BrokerError as exc:
        # Unknown whether Alpaca received it. reconcile() looks it up by client_order_id.
        log.error("Order %s send failed: %s", order.client_order_id, exc)
        db.commit()
        return False
    db.commit()
    _after_update(db, broker, order)  # it may already be filled
    db.commit()
    return True


def _place_stop(db: Session, broker: BrokerClient, position: StrategyPosition) -> None:
    count = db.scalar(
        select(func.count())
        .select_from(TradeOrder)
        .where(TradeOrder.position_id == position.id, TradeOrder.purpose == "stop")
    )
    order = _new_order(
        db,
        position,
        "stop",
        "sell",
        f"atp-{position.id.hex}-stop-{(count or 0) + 1}",
        stop_price=float(position.stop_price or 0),
    )
    _send(db, broker, order)


def _live_orders(db: Session, position_id: uuid.UUID, purpose: str) -> list[TradeOrder]:
    return list(
        db.scalars(
            select(TradeOrder).where(
                TradeOrder.position_id == position_id,
                TradeOrder.purpose == purpose,
                TradeOrder.status.not_in(FINAL_STATUSES),
            )
        )
    )


# ---------------------------------------------------------------- execute


def _market_date(broker: BrokerClient) -> tuple[bool, date]:
    clock = broker.get_clock()
    return clock.is_open, clock.timestamp.astimezone(MARKET_TZ).date()


def execute(db: Session, broker: BrokerClient, user_id: uuid.UUID | None = None) -> RunResult:
    """Send pending decisions through the risk engine and on to Alpaca.

    `broker` must be the account of the user(s) whose decisions are sent: with
    per-user Alpaca accounts the worker calls this once per user, passing `user_id`.
    """
    result = RunResult()
    is_open, today = _market_date(broker)
    if not is_open:
        result.notes.append("Market is closed")
        return result

    query = select(Decision).where(Decision.status == "pending")
    if user_id is not None:
        query = query.where(Decision.user_id == user_id)
    pending = list(db.scalars(query))
    for d in pending:
        if (today - d.as_of).days > DECISION_TTL_DAYS:
            d.status, d.risk_reasons = "expired", ["Signal is too old to act on"]
            result.expired += 1
    db.commit()

    users = {d.user_id for d in pending if d.status == "pending"}
    for uid in users:
        _execute_for_user(db, broker, uid, result)
    log.info("Execute: %s", result)
    return result


def _execute_for_user(
    db: Session, broker: BrokerClient, user_id: uuid.UUID, result: RunResult
) -> None:
    limits = risk_service.to_limits(risk_service.get_settings_row(db, user_id))
    account = broker.get_account()
    held = {p.symbol: int(p.qty) for p in broker.list_positions() if p.side == "long"}
    # Sells first: they free up cash and position slots for today's buys.
    decisions = db.scalars(
        select(Decision)
        .where(Decision.user_id == user_id, Decision.status == "pending")
        .order_by(Decision.action.desc(), Decision.created_at)
    )
    # Running totals so several buys in one run can't add up past the limits.
    cash, exposure, open_count = account.cash, account.long_market_value, len(held)

    for d in list(decisions):
        strategy = db.get(Strategy, d.strategy_id)
        version = db.get(StrategyVersion, d.strategy_version_id)
        assert strategy is not None and version is not None  # noqa: S101
        config = StrategyConfig.model_validate(version.config)
        price = float(d.price)
        base = dict(
            equity=account.equity,
            last_equity=account.last_equity,
            account_blocked=account.account_blocked or account.trading_blocked,
            market_open=True,
        )

        if d.action == "sell":
            position = db.scalar(
                select(StrategyPosition).where(
                    StrategyPosition.strategy_id == d.strategy_id,
                    StrategyPosition.symbol == d.symbol,
                    StrategyPosition.status == "open",
                )
            )
            if position is None:
                d.status, d.risk_reasons = "skipped", ["No open position to sell"]
                result.skipped += 1
                db.commit()
                continue
            ctx = RiskContext(
                **base,
                cash=cash,
                long_market_value=exposure,
                asset_tradable=True,
                open_positions=open_count,
                strategy_open_positions=0,
                strategy_max_positions=config.max_positions,
                already_holding_or_ordered=False,
                held_qty=held.get(d.symbol, 0),
            )
            check = check_order(OrderIntent(d.symbol, "sell", position.qty, price), ctx, limits)
            d.qty = position.qty
            if not check.approved:
                d.status, d.risk_reasons = "rejected", check.reasons
                result.rejected += 1
                db.commit()
                continue
            if not _release_stop(db, broker, position):
                result.notes.append(f"{d.symbol}: waiting for stop-loss to cancel")
                db.commit()
                continue  # stays pending; the next run tries again
            if position.status != "open":  # the stop filled first
                d.status, d.risk_reasons = "skipped", ["Stop-loss already closed the position"]
                result.skipped += 1
                db.commit()
                continue
            position.status = "closing"
            position.exit_reason = "; ".join(d.reasons)[:200]
            d.status, d.position_id, d.executed_at = "submitted", position.id, utcnow()
            order = _new_order(db, position, "exit", "sell", f"atp-{d.id.hex}-exit")
            _send(db, broker, order)
            result.submitted += 1
            continue

        # Buy
        if strategy.status != "active":
            d.status, d.risk_reasons = "skipped", [f"Strategy is {strategy.status}"]
            result.skipped += 1
            db.commit()
            continue
        atr_value = float(d.indicators.get("atr", 0))
        qty = rules.position_size(config, account.equity, price, atr_value, limits.max_position_pct)
        positions = _active_positions(db, d.strategy_id)
        asset = broker.get_asset(d.symbol)
        ctx = RiskContext(
            **base,
            cash=cash,
            long_market_value=exposure,
            asset_tradable=bool(asset and asset.tradable),
            open_positions=open_count,
            strategy_open_positions=len(positions),
            strategy_max_positions=config.max_positions,
            already_holding_or_ordered=any(p.symbol == d.symbol for p in positions),
        )
        check = check_order(OrderIntent(d.symbol, "buy", qty, price), ctx, limits)
        d.qty = qty
        if not check.approved:
            d.status, d.risk_reasons = "rejected", check.reasons
            result.rejected += 1
            db.commit()
            continue
        position = StrategyPosition(
            user_id=user_id,
            strategy_id=d.strategy_id,
            symbol=d.symbol,
            qty=qty,
            status="opening",
            atr_at_entry=atr_value,
        )
        db.add(position)
        db.flush()
        d.status, d.position_id, d.executed_at = "submitted", position.id, utcnow()
        order = _new_order(db, position, "entry", "buy", f"atp-{d.id.hex}-entry")
        _send(db, broker, order)
        cash -= qty * price
        exposure += qty * price
        open_count += 1
        result.submitted += 1


def _release_stop(db: Session, broker: BrokerClient, position: StrategyPosition) -> bool:
    """Cancel the position's stop so its shares can be sold. True once nothing is
    left holding the shares. If the stop filled meanwhile, the position is closed."""
    for stop in _live_orders(db, position.id, "stop"):
        if stop.broker_order_id:
            try:
                broker.cancel_order(stop.broker_order_id)
            except BrokerError as exc:
                log.warning("Cancel of stop %s failed: %s", stop.client_order_id, exc)
        for attempt in range(5):
            remote = broker.get_order_by_client_id(stop.client_order_id)
            if remote is None or remote.status in FINAL_STATUSES:
                break
            time.sleep(1 + attempt)
        if remote is None:
            stop.status = "not_submitted"
        else:
            _apply(stop, remote)
        _after_update(db, broker, stop)
        if stop.status not in FINAL_STATUSES:
            return False
    return True


# ---------------------------------------------------------------- reconcile


def reconcile(db: Session, broker: BrokerClient, user_id: uuid.UUID | None = None) -> RunResult:
    """Bring our order and position records in line with Alpaca (one user's, when given)."""
    result = RunResult()
    now = utcnow()
    orders = select(TradeOrder).where(TradeOrder.status.not_in(FINAL_STATUSES))
    positions = select(StrategyPosition).where(StrategyPosition.status == "open")
    if user_id is not None:
        orders = orders.where(TradeOrder.user_id == user_id)
        positions = positions.where(StrategyPosition.user_id == user_id)
    for order in db.scalars(orders):
        before = (order.status, order.filled_qty)
        remote = broker.get_order_by_client_id(order.client_order_id)
        if remote is None:
            if now - order.created_at < SUBMIT_GRACE:
                continue
            order.status = "not_submitted"
        else:
            _apply(order, remote)
        if (order.status, order.filled_qty) != before:
            result.updated += 1
            _after_update(db, broker, order)
        db.commit()

    # Any open position without a working stop gets one (e.g. a stop that failed to send).
    for position in db.scalars(positions):
        if not _live_orders(db, position.id, "stop"):
            _place_stop(db, broker, position)
            result.notes.append(f"Placed missing stop for {position.symbol}")
    db.commit()
    return result


def _after_update(db: Session, broker: BrokerClient, order: TradeOrder) -> None:
    position = db.get(StrategyPosition, order.position_id)
    assert position is not None  # noqa: S101
    done = order.status in FINAL_STATUSES
    if order.purpose == "entry" and done:
        if order.filled_qty > 0:
            strategy = db.get(Strategy, position.strategy_id)
            assert strategy is not None  # noqa: S101
            fill = float(order.filled_avg_price or 0)
            position.qty = order.filled_qty
            position.entry_price = fill
            filled_at = order.filled_at or utcnow()
            position.entry_date = filled_at.astimezone(MARKET_TZ).date()
            position.stop_price = rules.stop_price(
                config_of(strategy), fill, float(position.atr_at_entry)
            )
            position.status = "open"
            record(
                db,
                position.user_id,
                "position.opened",
                {"symbol": position.symbol, "qty": position.qty, "price": fill},
            )
            db.commit()
            _place_stop(db, broker, position)
        else:
            position.status = "cancelled"
            position.closed_at = utcnow()
    elif order.purpose in ("exit", "stop") and order.status == "filled":
        _close(db, position, order)
    elif order.purpose == "exit" and done:
        # The exit never happened: the position is still held. Re-protect it.
        position.status = "open"
        position.exit_reason = None
        db.commit()
        _place_stop(db, broker, position)
    elif order.purpose == "stop" and done and position.status == "open":
        # The stop was cancelled or expired outside this app. reconcile() places a new one.
        pass


def _close(db: Session, position: StrategyPosition, order: TradeOrder) -> None:
    position.status = "closed"
    position.exit_price = order.filled_avg_price
    position.closed_at = order.filled_at or utcnow()
    if order.purpose == "stop":
        position.exit_reason = f"Stop-loss at {float(position.stop_price or 0):.2f}"
    record(
        db,
        position.user_id,
        "position.closed",
        {
            "symbol": position.symbol,
            "qty": position.qty,
            "entry": float(position.entry_price or 0),
            "exit": float(order.filled_avg_price or 0),
            "reason": position.exit_reason,
        },
    )


# ---------------------------------------------------------------- kill switch


def set_kill_switch(
    db: Session,
    broker: BrokerClient | None,
    user_id: uuid.UUID,
    engaged: bool,
    close_positions: bool,
) -> tuple[int, int]:
    """Engaged: block new buys, drop pending buys, cancel unfilled entries.
    Stop-losses stay in place so held positions remain protected, unless
    close_positions is set, which sells everything in the paper account."""
    row = risk_service.get_settings_row(db, user_id)
    row.trading_enabled = not engaged
    cancelled = closed = 0
    if engaged:
        for d in db.scalars(
            select(Decision).where(
                Decision.user_id == user_id, Decision.status == "pending", Decision.action == "buy"
            )
        ):
            d.status, d.risk_reasons = "skipped", ["Kill switch engaged"]
        entries = db.scalars(
            select(TradeOrder).where(
                TradeOrder.user_id == user_id,
                TradeOrder.purpose == "entry",
                TradeOrder.status.not_in(FINAL_STATUSES),
            )
        )
        for order in entries:
            if order.broker_order_id and broker is not None:
                broker.cancel_order(order.broker_order_id)
                cancelled += 1
        if close_positions and broker is not None:
            closed = broker.close_all_positions()
            for position in db.scalars(
                select(StrategyPosition).where(
                    StrategyPosition.user_id == user_id,
                    StrategyPosition.status.in_(ACTIVE_POSITION),
                )
            ):
                for order in db.scalars(
                    select(TradeOrder).where(
                        TradeOrder.position_id == position.id,
                        TradeOrder.status.not_in(FINAL_STATUSES),
                    )
                ):
                    order.status = "canceled"
                position.status = "closed"
                position.closed_at = utcnow()
                position.exit_reason = "Closed by kill switch"
    record(
        db,
        user_id,
        "risk.kill_switch",
        {"engaged": engaged, "close_positions": close_positions, "orders_cancelled": cancelled},
    )
    db.commit()
    return cancelled, closed


def positions_since(db: Session, user_id: uuid.UUID, since: datetime | None = None):
    query = select(StrategyPosition).where(StrategyPosition.user_id == user_id)
    if since is not None:
        query = query.where(StrategyPosition.created_at >= since)
    return list(db.scalars(query.order_by(StrategyPosition.created_at.desc())))
