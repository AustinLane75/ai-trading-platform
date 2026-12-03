"""Is it still working? Live paper results compared with the strategy's backtest,
plus an optional checklist for moving to real money.

The comparison is deliberately simple statistics: the live average trade and win
rate are measured against what the backtest's own trades say is normal for that
many trades. A big shortfall is flagged early; a few bad trades are not.
"""

import math
import statistics
import uuid
from datetime import UTC, date, datetime

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.modules.audit.models import AuditEvent
from app.modules.backtest.models import BacktestRun
from app.modules.backtest.schemas import BacktestResults
from app.modules.execution.models import StrategyPosition
from app.modules.scorecard.grade import grade
from app.modules.scorecard.schemas import (
    Health,
    HealthCheck,
    Readiness,
    ReadinessItem,
    ReportCard,
    Scorecard,
)
from app.modules.strategies.models import Strategy

MIN_LIVE_TRADES = 5
READY_DAYS = 30
READY_TRADES = 20


def _baseline(db: Session, strategy: Strategy) -> BacktestRun | None:
    """The newest backtest of this strategy, preferring its current rules."""
    runs = list(
        db.scalars(
            select(BacktestRun)
            .where(BacktestRun.strategy_id == strategy.id)
            .order_by(BacktestRun.created_at.desc())
        )
    )
    same = [r for r in runs if r.strategy_version_id == strategy.current_version_id]
    return (same or runs or [None])[0]


def _running_since(db: Session, strategy: Strategy) -> date | None:
    """First time the strategy was activated (from the audit log)."""
    events = db.scalars(
        select(AuditEvent)
        .where(AuditEvent.event == "strategy.status", AuditEvent.user_id == strategy.user_id)
        .order_by(AuditEvent.created_at)
    )
    for e in events:
        if e.payload.get("strategy_id") == str(strategy.id) and e.payload.get("to") == "active":
            return e.created_at.date()
    return None


def _z(live: float, expected: float, spread: float, n: int) -> float:
    if spread <= 0 or n <= 0:
        return 0.0
    return (live - expected) / (spread / math.sqrt(n))


def _status(z: float) -> str:
    return "off" if z < -2 else "watch" if z < -1 else "ok"


def health(db: Session, strategy: Strategy, today: date | None = None) -> Health:
    today = today or datetime.now(UTC).date()
    since = _running_since(db, strategy)
    positions = list(
        db.scalars(select(StrategyPosition).where(StrategyPosition.strategy_id == strategy.id))
    )
    closed = [p for p in positions if p.status == "closed" and p.entry_price and p.exit_price]
    live_returns = [float(p.exit_price) / float(p.entry_price) - 1 for p in closed]
    base = _baseline(db, strategy)

    def result(status: str, headline: str, checks: list[HealthCheck] | None = None) -> Health:
        return Health(
            status=status,
            headline=headline,
            checks=checks or [],
            live_trades=len(closed),
            running_since=since,
            baseline_id=base.id if base else None,
            baseline_name=base.name if base else None,
            baseline_same_rules=bool(
                base and base.strategy_version_id == strategy.current_version_id
            ),
        )

    if since is None and not positions:
        return result("not_running", "Not running: activate it to start a paper track record.")
    if base is None:
        return result(
            "no_baseline",
            "No backtest: run one of this strategy so there is something to compare with.",
        )

    results = BacktestResults.model_validate(base.results)
    bt = [t.return_pct for t in results.trades if not t.open_at_end]
    if len(bt) < 2:
        return result(
            "no_baseline", "No backtest: its backtest made too few trades to compare with."
        )
    bt_mean, bt_sd = statistics.fmean(bt), statistics.stdev(bt)
    bt_win = sum(r > 0 for r in bt) / len(bt)
    years = max((results.segments[0].end - results.segments[0].start).days / 365.25, 0.1)
    per_year = len(bt) / years

    checks: list[HealthCheck] = []
    if since:
        expected_trades = per_year * max((today - since).days, 0) / 365.25
        if expected_trades >= 5:
            ratio = len(positions) / expected_trades
            checks.append(
                HealthCheck(
                    label="How often it trades",
                    live=f"{len(positions)} trades",
                    expected=f"about {expected_trades:.0f}",
                    status="watch" if ratio < 0.3 or ratio > 3 else "ok",
                )
            )

    n = len(live_returns)
    if n < MIN_LIVE_TRADES:
        return result(
            "too_early",
            f"Too early: {n} of {MIN_LIVE_TRADES} completed trades needed to judge.",
            checks,
        )

    live_mean = statistics.fmean(live_returns)
    live_win = sum(r > 0 for r in live_returns) / n
    z_mean = _z(live_mean, bt_mean, bt_sd, n)
    z_win = _z(live_win, bt_win, math.sqrt(bt_win * (1 - bt_win)), n)
    avg = HealthCheck(
        label="Average trade",
        live=f"{live_mean * 100:+.2f}%",
        expected=f"{bt_mean * 100:+.2f}%",
        status=_status(z_mean),
    )
    wins = HealthCheck(
        label="Winning trades",
        live=f"{live_win * 100:.0f}%",
        expected=f"{bt_win * 100:.0f}%",
        status=_status(z_win),
    )
    checks = [avg, wins, *checks]

    worst = min(z_mean, z_win)
    if worst < -2:
        return result(
            "off_track",
            "Off track: results are well below what the backtest says is normal. "
            "Consider pausing it and re-testing.",
            checks,
        )
    if worst < -1 or any(c.status != "ok" for c in checks):
        return result("watch", "Worth watching: a little below the backtest so far.", checks)
    return result("on_track", "On track: live results are in line with the backtest.", checks)


def readiness(card: ReportCard | None, h: Health, today: date | None = None) -> Readiness:
    """A guide, never a gate: real money can be used whenever the user chooses."""
    today = today or datetime.now(UTC).date()
    days = (today - h.running_since).days if h.running_since else 0
    items = [
        ReadinessItem(
            label="Backtest grade C or better",
            done=card is not None and card.grade in ("A", "B", "C"),
            detail=f"Grade {card.grade}" if card else "No backtest yet",
        ),
        ReadinessItem(
            label=f"Paper traded for {READY_DAYS} days",
            done=days >= READY_DAYS,
            detail=f"{days} days so far",
        ),
        ReadinessItem(
            label=f"{READY_TRADES} completed paper trades",
            done=h.live_trades >= READY_TRADES,
            detail=f"{h.live_trades} so far",
        ),
        ReadinessItem(
            label="Live results match the backtest",
            done=h.status == "on_track",
            detail=h.headline,
        ),
    ]
    return Readiness(done=sum(i.done for i in items), total=len(items), items=items)


def scorecard(db: Session, strategy: Strategy) -> Scorecard:
    base = _baseline(db, strategy)
    card = grade(BacktestResults.model_validate(base.results)) if base else None
    h = health(db, strategy)
    return Scorecard(
        strategy_id=strategy.id,
        strategy_name=strategy.name,
        strategy_status=strategy.status,
        report_card=card,
        health=h,
        readiness=readiness(card, h),
    )


def scorecards(db: Session, user_id: uuid.UUID) -> list[Scorecard]:
    strategies = db.scalars(
        select(Strategy)
        .where(Strategy.user_id == user_id, Strategy.status != "retired")
        .order_by(Strategy.name)
    )
    return [scorecard(db, s) for s in strategies]
