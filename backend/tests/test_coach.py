import json
import uuid
from collections.abc import Callable
from datetime import UTC, date, datetime, timedelta

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app import worker
from app.core.config import get_settings
from app.core.db import SessionLocal
from app.modules.ai import coach
from app.modules.ai.fake import FakeAI
from app.modules.ai.models import AIRequest, CoachReview
from app.modules.ai.schemas import AICoachExperiment, AICoachReview
from app.modules.auth.models import User
from app.modules.backtest.models import BacktestRun
from app.modules.broker.fake import FakeBroker
from app.modules.broker.schemas import EquityHistory, EquityPoint
from app.modules.execution.models import Decision, StrategyPosition
from app.modules.strategies import service as strategies
from app.modules.strategies.models import Strategy, StrategyVersion
from app.modules.strategies.schemas import TrendPullbackConfig
from tests.helpers import bars_frame, store_bars
from tests.test_scorecard import BACKTEST_TRADES, SPY, metrics, results

SUNDAY = date(2026, 12, 6)  # the week is Mon Nov 30 to Sun Dec 6


def answer(**experiment) -> Callable[[str], AICoachReview]:
    exp = {
        "strategy_number": 1,
        "setting": "rsi_entry_max",
        "value": 35,
        "title": "Test waiting for deeper dips",
        "why": "It shows whether pickier buys win more often.",
    } | experiment
    return lambda _: AICoachReview(
        headline="A busy week.",
        recap=["One", "Two", "Three", "Four", "Five"],
        lesson_title="Stops limit losses",
        lesson="A stop-loss sells for you when a trade goes wrong.",
        experiment=AICoachExperiment(**exp),
    )


def make_user(db: Session) -> User:
    user = User(email=f"{uuid.uuid4().hex[:8]}@example.com", password_hash="x")
    user.created_at = datetime(2026, 11, 1, tzinfo=UTC)
    db.add(user)
    db.commit()
    return user


def make_strategy(db: Session, user: User, backtest: bool = True) -> Strategy:
    s = strategies.create(db, user.id, "Mine", TrendPullbackConfig())
    if backtest:
        r = results(metrics(0.4), SPY, metrics(0.2, cagr=0.1), metrics(0.1, cagr=0.08),
                    BACKTEST_TRADES)  # fmt: skip
        db.add(
            BacktestRun(
                user_id=user.id,
                strategy_id=s.id,
                name="Mine",
                config={},
                params={},
                strategy_version_id=s.current_version_id,
                results=r.model_dump(mode="json"),
            )  # fmt: skip
        )
        db.commit()
    return s


def closed(s: Strategy, symbol: str, exit_price: float | None, at: datetime) -> StrategyPosition:
    return StrategyPosition(user_id=s.user_id, strategy_id=s.id, symbol=symbol, qty=10,
                            status="closed", atr_at_entry=2, entry_price=100,
                            entry_date=date(2026, 11, 20), exit_price=exit_price, closed_at=at,
                            exit_reason="Stop-loss")  # fmt: skip


def facts(ai: FakeAI) -> dict:
    return json.loads(ai.prompts[-1][1])


def test_numbers_cover_exactly_the_week(db: Session, ai: FakeAI) -> None:
    s = make_strategy(db, make_user(db))
    store_bars(db, "SPY", bars_frame([100, 101, 102, 104.04], end="2026-12-02"))
    db.add_all(
        [
            closed(s, "AAPL", 110, datetime(2026, 12, 1, 15, tzinfo=UTC)),
            closed(s, "MSFT", 95, datetime(2026, 12, 7, 4, 59, tzinfo=UTC)),  # Sun 11:59 PM ET
            closed(s, "OLD", 200, datetime(2026, 11, 30, 4, 59, tzinfo=UTC)),  # the Sunday before
            closed(s, "NEXT", 200, datetime(2026, 12, 7, 5, 1, tzinfo=UTC)),
            closed(s, "KILLED", None, datetime(2026, 12, 1, 15, tzinfo=UTC)),  # price unknown
            Decision(
                user_id=s.user_id,
                strategy_id=s.id,
                strategy_version_id=s.current_version_id,
                symbol="NVDA",
                action="buy",
                as_of=date(2026, 12, 1),
                price=100,
                status="rejected",
                risk_reasons=["Daily loss limit"],
                created_at=datetime(2026, 12, 1, 22, tzinfo=UTC),
            ),  # fmt: skip
        ]
    )
    db.commit()
    ai.answers[AICoachReview] = answer()
    review = coach.generate(db, ai, FakeBroker(), s.user_id, SUNDAY)

    assert (review.period_start, review.period_end) == (date(2026, 11, 30), SUNDAY)
    st = review.stats
    assert (st.completed, st.winners, st.realized_pl, st.blocked) == (2, 1, 50.0, 1)
    # Friday's close (100) to Wednesday's (104.04).
    assert st.benchmark_change == pytest.approx(104.04 / 100 - 1)
    assert st.account_change is not None
    assert len(review.recap) == 4  # trimmed

    sent = facts(ai)["strategies"][0]
    assert [t["symbol"] for t in sent["this_week"]["completed_trades"]] == ["AAPL", "MSFT"]
    assert sent["this_week"]["blocked_reasons"] == {"Daily loss limit": 1}
    assert sent["report_card"]["weak_spots"]


@pytest.mark.parametrize("hour", [0, 5, 14, 21])  # UTC: midnight UTC, midnight ET, open, close
def test_account_change_for_any_daily_timestamp(db: Session, ai: FakeAI, hour: int) -> None:
    s = make_strategy(db, make_user(db))
    broker = FakeBroker()
    days = [(11, 25, 90), (11, 27, 100), (11, 30, 101), (12, 4, 103), (12, 7, 500)]
    points = [
        EquityPoint(
            timestamp=datetime(2026, m, d, hour, tzinfo=UTC),
            equity=e,
            profit_loss=0,
            profit_loss_pct=0,
        )  # fmt: skip
        for m, d, e in days
    ]
    broker.get_equity_history = lambda period, timeframe: EquityHistory(
        period=period, timeframe=timeframe, base_value=100, points=points
    )
    ai.answers[AICoachReview] = answer()
    stats = coach.generate(db, ai, broker, s.user_id, SUNDAY).stats
    assert stats.account_change == pytest.approx(0.03)


def test_suggestion_changes_one_setting_and_nothing_real(db: Session, ai: FakeAI) -> None:
    s = make_strategy(db, make_user(db))
    ai.answers[AICoachReview] = answer()
    broker = FakeBroker()
    sug = coach.generate(db, ai, broker, s.user_id, SUNDAY).suggestion
    assert (sug.kind, sug.current, sug.proposed) == ("experiment", 40, 35)
    assert sug.config == TrendPullbackConfig(rsi_entry_max=35)
    # Advice only: no new version, no status change, no orders.
    db.expire_all()
    fresh = db.get(Strategy, s.id)
    assert fresh is not None and fresh.status == "draft"
    assert fresh.current_version is not None
    assert fresh.current_version.config["rsi_entry_max"] == 40
    assert db.scalar(select(func.count()).select_from(StrategyVersion)) == 1
    assert broker.placed == {}


@pytest.mark.parametrize(
    "bad",
    [
        {"value": 99},  # outside the allowed range
        {"value": 40},  # already the current value
        {"strategy_number": 7},
        {"setting": "sma_fast", "value": 200},  # must be shorter than the long average
        {"setting": "require_macd_rising", "value": 3},
    ],
)
def test_unusable_suggestions_are_dropped(db: Session, ai: FakeAI, bad: dict) -> None:
    s = make_strategy(db, make_user(db))
    ai.answers[AICoachReview] = answer(**bad)
    sug = coach.generate(db, ai, None, s.user_id, SUNDAY).suggestion
    assert (sug.kind, sug.config) == ("keep_going", None)


def test_on_off_setting(db: Session, ai: FakeAI) -> None:
    s = make_strategy(db, make_user(db))
    ai.answers[AICoachReview] = answer(setting="require_macd_rising", value=0)
    sug = coach.generate(db, ai, None, s.user_id, SUNDAY).suggestion
    assert (sug.current, sug.proposed) == (True, False)


def test_next_step_without_a_backtest_or_a_strategy(db: Session, ai: FakeAI) -> None:
    ai.answers[AICoachReview] = answer()
    user = make_user(db)
    assert coach.generate(db, ai, None, user.id, SUNDAY).suggestion.kind == "create_strategy"
    make_strategy(db, user, backtest=False)
    assert coach.generate(db, ai, None, user.id, SUNDAY).suggestion.kind == "run_backtest"


def test_coach_remembers_past_suggestions(db: Session, ai: FakeAI) -> None:
    s = make_strategy(db, make_user(db))
    ai.answers[AICoachReview] = answer()
    first = coach.generate(db, ai, None, s.user_id, SUNDAY)
    coach.generate(db, ai, None, s.user_id, SUNDAY + timedelta(days=7))
    assert facts(ai)["previous_suggestions"][0]["user_tested_it"] is False
    db.add(BacktestRun(user_id=s.user_id, name="Try", params={}, results={},
                       config=first.suggestion.config.model_dump(mode="json")))  # fmt: skip
    db.commit()
    coach.generate(db, ai, None, s.user_id, SUNDAY + timedelta(days=7))
    assert facts(ai)["previous_suggestions"][0]["user_tested_it"] is True


def test_due_once_a_week_with_catch_up(db: Session, ai: FakeAI) -> None:
    user = make_user(db)
    after = datetime(2026, 12, 6, 22, 5, tzinfo=UTC)  # Sunday 5:05 PM New York
    assert coach.due(db, user.id, after) is None  # no strategies, so nothing to review
    make_strategy(db, user)
    assert coach.due(db, user.id, after) == SUNDAY
    assert coach.due(db, user.id, after - timedelta(minutes=10)) == date(2026, 11, 29)
    assert coach.due(db, user.id, after + timedelta(days=3)) == SUNDAY  # computer was off

    ai.answers[AICoachReview] = answer()
    coach.generate(db, ai, None, user.id, SUNDAY)
    db.query(AIRequest).delete()
    db.commit()
    assert coach.due(db, user.id, after + timedelta(days=3)) is None
    assert coach.due(db, user.id, after + timedelta(days=7)) == SUNDAY + timedelta(days=7)


def test_failed_attempt_waits_before_retrying(db: Session) -> None:
    user = make_user(db)
    make_strategy(db, user)
    after = datetime(2026, 12, 6, 22, 5, tzinfo=UTC)
    db.add(AIRequest(user_id=user.id, kind="coach", model="m", status="error", created_at=after))
    db.commit()
    assert coach.due(db, user.id, after + timedelta(hours=1)) is None
    assert coach.due(db, user.id, after + timedelta(hours=21)) == SUNDAY


def test_new_users_are_not_reviewed_for_weeks_before_they_joined(db: Session) -> None:
    user = make_user(db)
    make_strategy(db, user)
    user.created_at = datetime(2026, 12, 8, tzinfo=UTC)
    db.commit()
    assert coach.due(db, user.id, datetime(2026, 12, 9, tzinfo=UTC)) is None


# --- API and worker ----------------------------------------------------------


def test_api_writes_replaces_and_reads(client: TestClient, auth: dict, ai: FakeAI) -> None:
    ai.answers[AICoachReview] = answer()
    assert client.get("/api/v1/ai/coach/latest", headers=auth).json() is None
    first = client.post("/api/v1/ai/coach", headers=auth)
    assert first.status_code == 200
    client.post("/api/v1/ai/coach", headers=auth)
    latest = client.get("/api/v1/ai/coach/latest", headers=auth).json()
    assert latest["headline"] == "A busy week."
    with SessionLocal() as db:
        assert db.scalar(select(func.count()).select_from(CoachReview)) == 1


def test_api_survives_broker_outage(
    client: TestClient, auth: dict, ai: FakeAI, broker: FakeBroker
) -> None:
    ai.answers[AICoachReview] = answer()
    broker.fail = True
    body = client.post("/api/v1/ai/coach", headers=auth).json()
    assert body["stats"]["account_change"] is None


def test_api_requires_login_and_respects_daily_limit(
    client: TestClient, auth: dict, monkeypatch
) -> None:
    assert client.post("/api/v1/ai/coach").status_code == 401
    monkeypatch.setattr(get_settings(), "ai_daily_request_limit", 0)
    assert client.post("/api/v1/ai/coach", headers=auth).status_code == 429


def test_worker_writes_each_review_once(db: Session, ai: FakeAI, monkeypatch) -> None:
    make_strategy(db, make_user(db))
    ai.answers[AICoachReview] = answer()
    monkeypatch.setattr(type(get_settings()), "openai_configured", property(lambda _: True))
    monkeypatch.setattr(worker, "get_ai_client", lambda: ai)
    monkeypatch.setattr(worker, "broker_for", lambda db, uid: FakeBroker())
    worker.write_coach_reviews()
    worker.write_coach_reviews()
    assert len(ai.prompts) == 1


def test_worker_skips_without_openai(db: Session) -> None:
    make_strategy(db, make_user(db))
    worker.write_coach_reviews()
    assert db.scalar(select(func.count()).select_from(CoachReview)) == 0
