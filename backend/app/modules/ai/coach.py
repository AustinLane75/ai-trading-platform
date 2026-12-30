"""The weekly coach: what your strategies did, one lesson, one thing to test.

It only advises. The numbers come from our own code, the AI writes the words, and
its one suggestion is a backtest of a single changed setting. The changed rules are
checked by the real strategy schema and are never saved to a strategy, activated or
traded from here.
"""

import json
import logging
import uuid
from collections import Counter
from dataclasses import dataclass
from datetime import UTC, date, datetime, time, timedelta

from pydantic import ValidationError
from sqlalchemy import func, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app.core.db import utcnow
from app.modules.ai.client import AIClient
from app.modules.ai.models import AIRequest, CoachReview
from app.modules.ai.schemas import (
    AICoachExperiment,
    AICoachReview,
    CoachReviewOut,
    CoachStats,
    CoachSuggestion,
)
from app.modules.ai.service import MARKET_TZ, _call
from app.modules.auth.models import User
from app.modules.backtest.models import BacktestRun
from app.modules.broker.client import BrokerClient, BrokerError
from app.modules.execution.models import Decision, StrategyPosition
from app.modules.market_data.service import load_bars
from app.modules.risk.service import get_settings_row
from app.modules.scorecard.schemas import Scorecard
from app.modules.scorecard.service import scorecard
from app.modules.strategies.models import Strategy
from app.modules.strategies.schemas import StrategyConfig

log = logging.getLogger(__name__)

BENCHMARK = "SPY"
WEEK = timedelta(days=7)
DUE_TIME = time(17, 0)  # Sundays, New York time
RETRY_AFTER = timedelta(hours=20)
# Caps on what is sent to the model, so the cost of a review can't grow with use.
MAX_STRATEGIES = 8
MAX_TRADES = 10

# Plain-English names, matching the labels on the Strategies page.
SETTING_LABELS = {
    "sma_fast": "Short-term average (days)",
    "sma_slow": "Long-term average (days)",
    "rsi_period": "RSI period (days)",
    "rsi_entry_max": "Buy when RSI is below",
    "require_macd_rising": "Wait for momentum to turn up",
    "min_down_days": "Down days in a row",
    "rsi_exit": "Sell when RSI is above",
    "exit_below_sma_fast": "Sell below short-term average",
    "exit_below_sma_slow": "Sell if the uptrend breaks",
    "max_holding_days": "Max days to hold",
    "stop_atr_multiple": "Stop-loss distance (x ATR)",
}

COACH_INSTRUCTIONS = """You are a patient trading coach writing a weekly review for a
beginner who runs automated strategies on a paper-trading website (simulated money).
You receive facts as JSON: the week's numbers, and for each strategy its settings,
its trades and signals this week, its backtest report card and whether its paper
results match its backtest.

- Use only the facts given. If something is missing, say so briefly, never guess.
- Plain English. Explain any trading term in a few words the first time you use it.
  Use the setting labels, not their keys. Do not use the word "app".
- "recap": two to four points on what the strategies did: buys, sells and their
  gain or loss, and anything the risk limits blocked and why. Compare the account
  with SPY only if both numbers are given. A quiet week is normal; say so plainly.
- "lesson": teach one idea that this week's facts illustrate, such as why a stop-loss
  sold, why a limit blocked a buy, or why a few trades prove little. Be kind and
  honest: do not praise luck or scold a normal loss.
- "experiment": one backtest to try, changing exactly one setting of one numbered
  strategy to a value inside its range and different from its current value. Base it
  on a weak spot in its report card or a pattern over many trades, never on one or
  two trades from this week. Do not repeat a previous suggestion. If a strategy has
  no report card, or nothing is worth testing, return null.
  Word it as a question to test, not a change to make to the running strategy.
- Never predict prices or returns, and never tell the user to buy or sell a stock,
  use real money, or take more risk."""


@dataclass
class _Week:
    start: date
    end: date  # inclusive

    @property
    def start_at(self) -> datetime:
        return datetime.combine(self.start, time.min, MARKET_TZ)

    @property
    def end_at(self) -> datetime:
        return datetime.combine(self.end + timedelta(days=1), time.min, MARKET_TZ)


def _change(series: list[tuple[date, float]], start: date, end: date) -> float | None:
    """Change from the last value before `start` to the last value up to `end`."""
    before = [v for d, v in series if d < start and v > 0]
    during = [v for d, v in series if start <= d <= end and v > 0]
    return during[-1] / before[-1] - 1 if before and during else None


def _benchmark_change(db: Session, week: _Week) -> float | None:
    frame = load_bars(db, BENCHMARK).tail(30)
    days = [ts.astimezone(MARKET_TZ).date() for ts in frame.index]
    return _change(list(zip(days, frame["close"], strict=True)), week.start, week.end)


def _account_change(broker: BrokerClient | None, week: _Week) -> float | None:
    if broker is None:
        return None
    try:
        history = broker.get_equity_history("1M", "1D")
    except BrokerError as exc:
        log.warning("Weekly review without account history: %s", exc)
        return None
    # Alpaca only sends trading days but doesn't document the time of day it stamps
    # them with. If New York dates land on a Sunday, they are stamped at midnight UTC.
    days = [p.timestamp.astimezone(MARKET_TZ).date() for p in history.points]
    if any(d.weekday() == 6 for d in days):
        days = [p.timestamp.astimezone(UTC).date() for p in history.points]
    equity = [p.equity for p in history.points]
    return _change(list(zip(days, equity, strict=True)), week.start, week.end)


def _pct(value: float | None) -> float | None:
    return None if value is None else round(value * 100, 2)


def _trade(p: StrategyPosition) -> dict:
    entry, exit_ = float(p.entry_price), float(p.exit_price)
    return {
        "symbol": p.symbol,
        "gain_usd": round((exit_ - entry) * p.qty, 2),
        "gain_pct": _pct(exit_ / entry - 1),
        "why_sold": p.exit_reason,
    }


def _strategy_facts(
    number: int,
    strategy: Strategy,
    card: Scorecard,
    decisions: list[Decision],
    opened: list[StrategyPosition],
    closed: list[StrategyPosition],
) -> dict:
    config = strategy.current_version.config if strategy.current_version else {}
    rc = card.report_card
    blocked = [d for d in decisions if d.status == "rejected"]
    return {
        "number": number,
        "name": strategy.name,
        "status": strategy.status,
        "settings": {k: config[k] for k in SETTING_LABELS if k in config},
        "this_week": {
            "signals": len(decisions),
            "bought": [p.symbol for p in opened][:MAX_TRADES],
            "completed_trades": [_trade(p) for p in closed][:MAX_TRADES],
            "completed_count": len(closed),
            "blocked_count": len(blocked),
            "blocked_reasons": dict(
                Counter(r for d in blocked for r in d.risk_reasons).most_common(4)
            ),
        },
        "still_working": {"status": card.health.status, "summary": card.health.headline},
        "completed_trades_ever": card.health.live_trades,
        "report_card": {
            "grade": rc.grade,
            "summary": rc.summary,
            "weak_spots": [f"{c.label}: {c.detail}" for c in rc.checks if c.mark != "pass"],
        }
        if rc
        else None,
    }


def _ranges() -> dict:
    """Allowed ranges, from the real schema so they can't drift from it."""
    spec = StrategyConfig.model_json_schema()["properties"]
    return {
        key: {
            "label": label,
            "range": "on/off"
            if spec[key]["type"] == "boolean"
            else [spec[key]["minimum"], spec[key]["maximum"]],
        }
        for key, label in SETTING_LABELS.items()
    }


def _previous(db: Session, user_id: uuid.UUID, before: date) -> list[dict]:
    """Recent experiments and whether the user has backtested them since."""
    rows = db.scalars(
        select(CoachReview)
        .where(CoachReview.user_id == user_id, CoachReview.period_end < before)
        .order_by(CoachReview.period_end.desc())
        .limit(4)
    )
    out = []
    for row in rows:
        s = row.content["suggestion"]
        if s["kind"] != "experiment":
            continue
        tested = db.scalar(
            select(func.count())
            .select_from(BacktestRun)
            .where(BacktestRun.user_id == user_id, BacktestRun.config == s["config"])
        )
        out.append(
            {
                "week_ending": row.period_end.isoformat(),
                "strategy": s["strategy_name"],
                "setting": s["setting"],
                "value": s["proposed"],
                "user_tested_it": bool(tested),
            }
        )
    return out


def _experiment(
    exp: AICoachExperiment | None, strategies: list[Strategy], cards: list[Scorecard]
) -> CoachSuggestion | None:
    """Turn the AI's idea into rules we would accept, or drop it."""
    if exp is None or not 1 <= exp.strategy_number <= len(strategies):
        return None
    strategy = strategies[exp.strategy_number - 1]
    if strategy.current_version is None or cards[exp.strategy_number - 1].report_card is None:
        return None
    current = StrategyConfig.model_validate(strategy.current_version.config)
    before = getattr(current, exp.setting)
    value: float | bool = exp.value
    if isinstance(before, bool):
        if exp.value not in (0, 1):
            return None
        value = bool(exp.value)
    try:
        config = StrategyConfig.model_validate(current.model_dump() | {exp.setting: value})
    except ValidationError as exc:
        log.info("Coach suggestion dropped: %s", exc.errors()[0]["msg"])
        return None
    after = getattr(config, exp.setting)
    if after == before:
        return None
    return CoachSuggestion(
        kind="experiment",
        title=exp.title,
        why=exp.why,
        strategy_id=strategy.id,
        strategy_name=strategy.name,
        setting=exp.setting,
        setting_label=SETTING_LABELS[exp.setting],
        current=before,
        proposed=after,
        config=config,
    )


def _fallback(strategies: list[Strategy], cards: list[Scorecard]) -> CoachSuggestion:
    """A sensible next step when there is no usable experiment."""
    if not strategies:
        return CoachSuggestion(
            kind="create_strategy",
            title="Create your first strategy",
            why="Describe how you want to trade in plain English and save it as a draft. "
            "Drafts never trade until you activate them.",
        )
    for strategy, card in zip(strategies, cards, strict=True):
        if card.report_card is None:
            return CoachSuggestion(
                kind="run_backtest",
                title=f"Backtest {strategy.name}",
                why="It has no report card yet. A backtest shows how its rules would have done "
                "on past prices, and gives your paper results something to be compared with.",
                strategy_id=strategy.id,
                strategy_name=strategy.name,
            )
    return CoachSuggestion(
        kind="keep_going",
        title="Change nothing this week",
        why="More completed trades will tell you more than another tweak. "
        "Changing rules too often makes it hard to see what works.",
    )


def _to_out(row: CoachReview) -> CoachReviewOut:
    return CoachReviewOut(
        period_start=row.period_end - WEEK + timedelta(days=1),
        period_end=row.period_end,
        model=row.model,
        created_at=row.created_at,
        **row.content,
    )


def latest(db: Session, user_id: uuid.UUID) -> CoachReviewOut | None:
    row = db.scalar(
        select(CoachReview)
        .where(CoachReview.user_id == user_id)
        .order_by(CoachReview.period_end.desc())
        .limit(1)
    )
    return _to_out(row) if row else None


def due(db: Session, user_id: uuid.UUID, now: datetime | None = None) -> date | None:
    """The Sunday whose automatic review still has to be written, or None.

    Skips users with no strategies or who joined after that Sunday, and waits a
    while after any attempt, so a failing request is never repeated every hour.
    """
    now = (now or utcnow()).astimezone(MARKET_TZ)
    sunday = now.date() - timedelta(days=(now.weekday() + 1) % 7)
    if now < datetime.combine(sunday, DUE_TIME, MARKET_TZ):
        sunday -= WEEK
    due_at = datetime.combine(sunday, DUE_TIME, MARKET_TZ)
    joined = db.scalar(select(User.created_at).where(User.id == user_id))
    if joined is None or joined > due_at:
        return None
    if not db.scalar(
        select(func.count())
        .select_from(Strategy)
        .where(Strategy.user_id == user_id, Strategy.status != "retired")
    ):
        return None
    if db.scalar(
        select(func.count())
        .select_from(CoachReview)
        .where(CoachReview.user_id == user_id, CoachReview.period_end >= sunday)
    ):
        return None
    if db.scalar(
        select(func.count())
        .select_from(AIRequest)
        .where(
            AIRequest.user_id == user_id,
            AIRequest.kind == "coach",
            AIRequest.created_at > now - RETRY_AFTER,
        )
    ):
        return None
    return sunday


def generate(
    db: Session,
    ai: AIClient,
    broker: BrokerClient | None,
    user_id: uuid.UUID,
    period_end: date | None = None,
) -> CoachReviewOut:
    """Review the seven days up to `period_end` (default today). One AI request."""
    end = period_end or datetime.now(MARKET_TZ).date()
    week = _Week(start=end - WEEK + timedelta(days=1), end=end)

    decisions = list(
        db.scalars(
            select(Decision).where(
                Decision.user_id == user_id,
                Decision.created_at >= week.start_at,
                Decision.created_at < week.end_at,
            )
        )
    )
    opened = list(
        db.scalars(
            select(StrategyPosition)
            .where(
                StrategyPosition.user_id == user_id,
                StrategyPosition.entry_price.is_not(None),
                StrategyPosition.entry_date.between(week.start, week.end),
            )
            .order_by(StrategyPosition.entry_date)
        )
    )
    closed = list(
        db.scalars(
            select(StrategyPosition)
            .where(
                StrategyPosition.user_id == user_id,
                StrategyPosition.status == "closed",
                StrategyPosition.entry_price.is_not(None),
                StrategyPosition.exit_price.is_not(None),
                StrategyPosition.closed_at >= week.start_at,
                StrategyPosition.closed_at < week.end_at,
            )
            .order_by(StrategyPosition.closed_at)
        )
    )
    gains = [(float(p.exit_price) - float(p.entry_price)) * p.qty for p in closed]
    stats = CoachStats(
        account_change=_account_change(broker, week),
        benchmark_change=_benchmark_change(db, week),
        bought=len(opened),
        completed=len(closed),
        winners=sum(g > 0 for g in gains),
        realized_pl=round(sum(gains), 2),
        blocked=sum(d.status == "rejected" for d in decisions),
    )

    # Active strategies first, so the cap never hides one that is trading.
    order = {"active": 0, "paused": 1}
    strategies = sorted(
        db.scalars(
            select(Strategy).where(Strategy.user_id == user_id, Strategy.status != "retired")
        ),
        key=lambda s: (order.get(s.status, 2), s.name),
    )[:MAX_STRATEGIES]
    cards = [scorecard(db, s) for s in strategies]

    facts = {
        "week": {"from": week.start.isoformat(), "to": week.end.isoformat()},
        "paper_trading": True,
        "trading_switched_on": get_settings_row(db, user_id).trading_enabled,
        "numbers": {
            "account_change_pct": _pct(stats.account_change),
            "spy_change_pct": _pct(stats.benchmark_change),
            "bought": stats.bought,
            "completed_trades": stats.completed,
            "winning_trades": stats.winners,
            "gain_on_completed_trades_usd": stats.realized_pl,
            "buys_or_sells_blocked_by_risk_limits": stats.blocked,
        },
        "strategies": [
            _strategy_facts(
                i,
                s,
                card,
                [d for d in decisions if d.strategy_id == s.id],
                [p for p in opened if p.strategy_id == s.id],
                [p for p in closed if p.strategy_id == s.id],
            )
            for i, (s, card) in enumerate(zip(strategies, cards, strict=True), start=1)
        ],
        "setting_guide": _ranges(),
        "previous_suggestions": _previous(db, user_id, week.end),
    }
    answer: AICoachReview = _call(
        db, ai, user_id, "coach", COACH_INSTRUCTIONS,
        json.dumps(facts, default=str), AICoachReview, 2000,
    )  # fmt: skip

    suggestion = _experiment(answer.experiment, strategies, cards) or _fallback(strategies, cards)
    values = {
        "content": {
            "headline": answer.headline,
            "stats": stats.model_dump(mode="json"),
            "recap": answer.recap[:4],
            "lesson_title": answer.lesson_title,
            "lesson": answer.lesson,
            "suggestion": suggestion.model_dump(mode="json"),
        },
        "model": ai.model,
        "created_at": utcnow(),
    }
    db.execute(
        insert(CoachReview)
        .values(id=uuid.uuid4(), user_id=user_id, period_end=end, **values)
        .on_conflict_do_update(index_elements=["user_id", "period_end"], set_=values)
    )
    db.commit()
    return _to_out(
        db.scalar(
            select(CoachReview)
            .where(CoachReview.user_id == user_id, CoachReview.period_end == end)
            .execution_options(populate_existing=True)
        )
    )
