"""The whole paper-trading loop against the fake broker: signal -> risk -> order ->
fill -> stop-loss -> exit, plus the failure cases that matter most."""

import uuid

import pytest
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.modules.auth.models import User
from app.modules.broker.client import BrokerError
from app.modules.broker.fake import FakeBroker
from app.modules.broker.schemas import Position
from app.modules.execution import service
from app.modules.execution.models import Decision, StrategyPosition, TradeOrder
from app.modules.strategies import service as strategies
from app.modules.strategies.schemas import TrendPullbackConfig
from app.modules.watchlists.service import list_for_user
from tests.helpers import bars_frame, pullback_closes, store_bars

# auth fixture registers austin@example.com and creates the default watchlist.


@pytest.fixture
def user_id(db: Session, auth: dict) -> uuid.UUID:
    list_for_user(db, db.scalar(select(User.id)))  # creates the default watchlist
    return db.scalar(select(User.id).where(User.email == "austin@example.com"))


@pytest.fixture
def strategy_id(db: Session, user_id: uuid.UUID) -> uuid.UUID:
    s = strategies.create(db, user_id, "Pullback", TrendPullbackConfig())
    strategies.set_status(db, user_id, s.id, "active")
    store_bars(db, "AAPL", bars_frame(pullback_closes()))
    return s.id


@pytest.fixture
def open_broker(broker: FakeBroker) -> FakeBroker:
    broker.market_open = True
    broker.fill_price["AAPL"] = 216.5
    return broker


def decisions(db: Session) -> list[Decision]:
    db.expire_all()
    return list(db.scalars(select(Decision).order_by(Decision.created_at)))


def position(db: Session) -> StrategyPosition:
    db.expire_all()
    return db.scalars(select(StrategyPosition)).one()


def hold(broker: FakeBroker, symbol: str, qty: int) -> None:
    broker.positions.append(
        Position(
            symbol=symbol,
            side="long",
            qty=qty,
            avg_entry_price=216.5,
            current_price=216.5,
            market_value=216.5 * qty,
            cost_basis=216.5 * qty,
            unrealized_pl=0,
            unrealized_pl_pct=0,
            unrealized_intraday_pl=0,
            change_today_pct=0,
        )
    )


def test_evaluate_creates_one_pending_decision(db: Session, strategy_id: uuid.UUID) -> None:
    assert service.evaluate(db).created == 1
    assert service.evaluate(db).created == 0  # re-running never duplicates
    [d] = decisions(db)
    assert (d.symbol, d.action, d.status) == ("AAPL", "buy", "pending")
    assert str(d.as_of) == "2026-11-30"
    assert len(d.reasons) == 4


def test_draft_strategies_are_not_evaluated(db: Session, user_id: uuid.UUID) -> None:
    strategies.create(db, user_id, "Draft", TrendPullbackConfig())
    store_bars(db, "AAPL", bars_frame(pullback_closes()))
    assert service.evaluate(db).created == 0


def test_nothing_trades_while_market_is_closed(
    db: Session, strategy_id: uuid.UUID, broker: FakeBroker
) -> None:
    service.evaluate(db)
    result = service.execute(db, broker)
    assert result.notes == ["Market is closed"]
    assert broker.placed == {}
    assert decisions(db)[0].status == "pending"


def test_full_cycle_entry_stop_and_exit(
    db: Session, strategy_id: uuid.UUID, open_broker: FakeBroker
) -> None:
    broker = open_broker
    service.evaluate(db)
    result = service.execute(db, broker)
    assert result.submitted == 1

    [d] = decisions(db)
    assert d.status == "submitted"
    # Equity 101,250 x 10% cap / 216.10 = 46 shares (risk sizing alone would allow ~205).
    assert d.qty == 46
    entry = broker.placed[f"atp-{d.id.hex}-entry"]
    assert (entry.side, entry.type, entry.time_in_force, entry.qty) == ("buy", "market", "day", 46)

    # Entry filled: reconcile opens the position and places a GTC stop below it.
    service.reconcile(db, broker)
    p = position(db)
    assert p.status == "open"
    assert float(p.entry_price) == 216.5
    expected_stop = round(216.5 - 2 * float(p.atr_at_entry), 2)
    assert float(p.stop_price) == expected_stop
    stop = broker.placed[f"atp-{p.id.hex}-stop-1"]
    assert (stop.type, stop.time_in_force, stop.stop_price) == ("stop", "gtc", expected_stop)

    # Reconciling again changes nothing and places no second stop.
    service.reconcile(db, broker)
    assert len(broker.placed) == 2

    # An exit signal: the stop is cancelled first, then a market sell goes out.
    hold(broker, "AAPL", 46)
    exit_decision = Decision(
        user_id=p.user_id,
        strategy_id=strategy_id,
        strategy_version_id=d.strategy_version_id,
        symbol="AAPL",
        action="sell",
        as_of=d.as_of,
        price=225,
        reasons=["RSI 72.0 rose above 70"],
        indicators={},
    )
    db.add(exit_decision)
    db.commit()
    assert service.execute(db, broker).submitted == 1
    assert broker.placed[stop.client_order_id].status == "canceled"
    exit_order = broker.placed[f"atp-{exit_decision.id.hex}-exit"]
    assert (exit_order.side, exit_order.qty) == ("sell", 46)

    service.reconcile(db, broker)
    p = position(db)
    assert p.status == "closed"
    assert p.exit_reason == "RSI 72.0 rose above 70"


def test_stop_loss_fill_closes_position(
    db: Session, strategy_id: uuid.UUID, open_broker: FakeBroker
) -> None:
    service.evaluate(db)
    service.execute(db, open_broker)
    service.reconcile(db, open_broker)
    p = position(db)
    open_broker.set_status(f"atp-{p.id.hex}-stop-1", "filled", price=float(p.stop_price))
    service.reconcile(db, open_broker)
    p = position(db)
    assert p.status == "closed"
    assert p.exit_reason.startswith("Stop-loss at")


def test_risk_rejection_is_logged_with_reasons(
    db: Session, strategy_id: uuid.UUID, open_broker: FakeBroker, user_id: uuid.UUID
) -> None:
    service.set_kill_switch(db, open_broker, user_id, engaged=True, close_positions=False)
    service.evaluate(db)
    service.execute(db, open_broker)
    [d] = decisions(db)
    assert d.status == "rejected"
    assert any("Kill switch" in r for r in d.risk_reasons)
    assert open_broker.placed == {}


def test_kill_switch_skips_pending_buys_and_cancels_unfilled_entries(
    db: Session, strategy_id: uuid.UUID, open_broker: FakeBroker, user_id: uuid.UUID
) -> None:
    open_broker.auto_fill = False
    service.evaluate(db)
    service.execute(db, open_broker)
    cancelled, _ = service.set_kill_switch(db, open_broker, user_id, True, False)
    assert cancelled == 1
    service.reconcile(db, open_broker)
    assert position(db).status == "cancelled"


def test_paused_strategy_does_not_buy(
    db: Session, strategy_id: uuid.UUID, open_broker: FakeBroker, user_id: uuid.UUID
) -> None:
    service.evaluate(db)
    strategies.set_status(db, user_id, strategy_id, "paused")
    service.execute(db, open_broker)
    assert decisions(db)[0].status == "skipped"
    assert open_broker.placed == {}


def test_crash_during_send_never_double_orders(
    db: Session, strategy_id: uuid.UUID, open_broker: FakeBroker, monkeypatch
) -> None:
    """Alpaca got the order but we crashed before saving the reply. Reconcile must
    find it by client_order_id instead of sending another."""
    real_submit = open_broker.submit_market_order

    def submit_then_fail(*args, **kwargs):
        real_submit(*args, **kwargs)
        raise BrokerError("connection reset")

    monkeypatch.setattr(open_broker, "submit_market_order", submit_then_fail)
    service.evaluate(db)
    service.execute(db, open_broker)
    order = db.scalars(select(TradeOrder)).one()
    assert order.broker_order_id is None  # we never heard back

    service.reconcile(db, open_broker)
    db.expire_all()
    entries = [o for o in open_broker.placed.values() if o.side == "buy"]
    assert len(entries) == 1
    assert position(db).status == "open"


def test_order_that_never_reached_alpaca_is_written_off(
    db: Session, strategy_id: uuid.UUID, open_broker: FakeBroker, monkeypatch
) -> None:
    def fail(*args, **kwargs):
        raise BrokerError("timeout")

    monkeypatch.setattr(open_broker, "submit_market_order", fail)
    monkeypatch.setattr(service, "SUBMIT_GRACE", service.timedelta(0))
    service.evaluate(db)
    service.execute(db, open_broker)
    service.reconcile(db, open_broker)
    assert position(db).status == "cancelled"
    assert db.scalars(select(TradeOrder)).one().status == "not_submitted"


def test_duplicate_position_blocked(
    db: Session, strategy_id: uuid.UUID, open_broker: FakeBroker
) -> None:
    service.evaluate(db)
    service.execute(db, open_broker)
    service.reconcile(db, open_broker)
    # A second buy signal for the same symbol on a later day.
    [d] = decisions(db)
    db.add(
        Decision(
            user_id=d.user_id,
            strategy_id=d.strategy_id,
            strategy_version_id=d.strategy_version_id,
            symbol="AAPL",
            action="buy",
            as_of=d.as_of.replace(day=27),
            price=d.price,
            reasons=[],
            indicators=d.indicators,
        )
    )
    db.commit()
    service.execute(db, open_broker)
    second = decisions(db)[-1]
    assert second.status == "rejected"
    assert any("already holds" in r for r in second.risk_reasons)


def test_held_position_gets_exit_signal(
    db: Session, strategy_id: uuid.UUID, open_broker: FakeBroker
) -> None:
    service.evaluate(db)
    service.execute(db, open_broker)
    service.reconcile(db, open_broker)
    p = position(db)
    p.entry_date = p.entry_date.replace(month=10, day=1)  # held ~40 bars
    db.commit()
    assert service.evaluate(db).created == 1
    assert decisions(db)[-1].action == "sell"
