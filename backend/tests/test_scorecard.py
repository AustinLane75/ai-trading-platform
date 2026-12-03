import uuid
from datetime import UTC, date, datetime, timedelta

from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.modules.audit.models import AuditEvent
from app.modules.auth.models import User
from app.modules.backtest.models import BacktestRun
from app.modules.backtest.schemas import BacktestResults, Metrics, Segment, TradeOut
from app.modules.execution.models import StrategyPosition
from app.modules.scorecard import service
from app.modules.scorecard.grade import grade
from app.modules.strategies import service as strategies
from app.modules.strategies.schemas import TrendPullbackConfig

D = date(2020, 1, 1)


def metrics(ret: float, cagr: float | None = None, dd: float = -0.1, sharpe: float = 1.2,
            trades: int = 40) -> Metrics:  # fmt: skip
    return Metrics(total_return=ret, cagr=cagr if cagr is not None else ret / 5,
                   max_drawdown=dd, volatility=0.15, sharpe=sharpe, trades=trades)  # fmt: skip


def results(full: Metrics, bench: Metrics, train: Metrics, test: Metrics,
            trades: list[TradeOut] | None = None) -> BacktestResults:  # fmt: skip
    def seg(name: str, s: Metrics, b: Metrics) -> Segment:
        return Segment(name=name, label=name, start=D, end=D + timedelta(days=5 * 365),
                       strategy=s, benchmark=b, signals=1, rejected={})  # fmt: skip

    return BacktestResults(
        segments=[seg("full", full, bench), seg("train", train, bench),
                  seg("validation", train, bench), seg("test", test, bench)],  # fmt: skip
        equity=[], trades=trades or [], symbols=["SPY"], symbols_without_data=[],
        first_bar=D, last_bar=D, benchmark_symbol="SPY", notes=[],
    )  # fmt: skip


SPY = metrics(0.5, dd=-0.25, sharpe=0.8)


def test_strong_strategy_gets_an_a() -> None:
    card = grade(
        results(metrics(0.8, dd=-0.12), SPY, metrics(0.4, cagr=0.1), metrics(0.1, cagr=0.08))
    )
    assert card is not None
    assert (card.grade, card.score) == ("A", 100)
    assert all(c.mark == "pass" for c in card.checks)


def test_losing_strategy_fails() -> None:
    card = grade(results(metrics(-0.2, dd=-0.5, sharpe=-0.3), SPY, metrics(0.1), metrics(-0.15)))
    assert card is not None and card.grade == "F"
    assert card.checks[0].detail == "-20.0% vs SPY +50.0%"


def test_weak_out_of_sample_gets_partial_credit() -> None:
    card = grade(results(metrics(0.8), SPY, metrics(0.6, cagr=0.2), metrics(0.02, cagr=0.02)))
    assert card is not None
    oos = next(c for c in card.checks if c.key == "out_of_sample")
    assert (oos.mark, oos.points) == ("partial", 12)
    assert card.grade == "B"


def test_too_few_trades_caps_the_grade() -> None:
    few = metrics(0.8, dd=-0.12, trades=6)
    card = grade(results(few, SPY, metrics(0.4, cagr=0.1), metrics(0.1, cagr=0.08)))
    assert card is not None
    assert card.grade == "C"
    assert "luck" in card.summary


# --- Is it still working? ---------------------------------------------------


def trade(ret: float) -> TradeOut:
    return TradeOut(symbol="SPY", qty=10, entry_date=D, entry_price=100, exit_date=D,
                    exit_price=100 * (1 + ret), exit_reason="x", held_days=5, pnl=ret * 1000,
                    return_pct=ret, open_at_end=False)  # fmt: skip


BACKTEST_TRADES = [trade(r) for r in [0.03, 0.02, -0.01, 0.04, -0.02, 0.03, 0.01, -0.01] * 5]


def setup(db: Session, live: list[float], days_running: int = 60, backtest: bool = True):  # noqa: ANN201
    user = User(email=f"{uuid.uuid4().hex[:8]}@example.com", password_hash="x")
    db.add(user)
    db.commit()
    s = strategies.create(db, user.id, "Mine", TrendPullbackConfig())
    strategies.set_status(db, user.id, s.id, "active")
    event = db.scalars(select(AuditEvent).where(AuditEvent.event == "strategy.status")).all()[-1]
    event.created_at = datetime.now(UTC) - timedelta(days=days_running)
    if backtest:
        r = results(metrics(0.8, dd=-0.12), SPY, metrics(0.4, cagr=0.1), metrics(0.1, cagr=0.08),
                    BACKTEST_TRADES)  # fmt: skip
        run = BacktestRun(user_id=user.id, strategy_id=s.id, name="Mine", config={}, params={},
                          results=r.model_dump(mode="json"))  # fmt: skip
        run.strategy_version_id = s.current_version_id
        db.add(run)
    for ret in live:
        db.add(StrategyPosition(user_id=user.id, strategy_id=s.id, symbol="SPY", qty=10,
                                status="closed", atr_at_entry=2, entry_price=100,
                                entry_date=D, exit_price=100 * (1 + ret)))  # fmt: skip
    db.commit()
    return s


def test_too_early_with_few_live_trades(db: Session) -> None:
    h = service.health(db, setup(db, [0.02, -0.01]))
    assert h.status == "too_early"
    assert h.live_trades == 2
    assert h.baseline_same_rules


def test_on_track_when_live_matches_backtest(db: Session) -> None:
    h = service.health(db, setup(db, [0.03, 0.02, -0.01, 0.04, -0.02, 0.03, 0.01, -0.01]))
    assert h.status == "on_track"
    assert [c.label for c in h.checks][:2] == ["Average trade", "Winning trades"]


def test_off_track_when_live_is_far_worse(db: Session) -> None:
    h = service.health(db, setup(db, [-0.03, -0.02, -0.04, -0.01, -0.03, -0.02]))
    assert h.status == "off_track"
    assert "pausing" in h.headline


def test_no_baseline_without_a_backtest(db: Session) -> None:
    h = service.health(db, setup(db, [], backtest=False))
    assert h.status == "no_baseline"


def test_flags_a_strategy_that_trades_far_less_than_tested(db: Session) -> None:
    # 40 backtest trades in 5 years = 8 a year; after 4 years about 32 are expected.
    h = service.health(db, setup(db, [0.03, 0.02, 0.01, 0.02, 0.03], days_running=1460))
    activity = next(c for c in h.checks if c.label == "How often it trades")
    assert activity.status == "watch"
    assert h.status == "watch"


def test_readiness_is_a_guide(db: Session) -> None:
    card = service.scorecard(db, setup(db, [0.03] * 20 + [-0.01] * 5, days_running=45))
    assert card.report_card and card.report_card.grade == "A"
    r = card.readiness
    assert [i.done for i in r.items] == [True, True, True, card.health.status == "on_track"]
    assert r.total == 4


# --- API --------------------------------------------------------------------


def test_scorecards_api(client: TestClient, auth: dict) -> None:
    s = client.post("/api/v1/strategies", json={"name": "Mine", "config": {}}, headers=auth).json()
    listed = client.get("/api/v1/scorecards", headers=auth).json()
    assert [c["strategy_name"] for c in listed] == ["Mine"]
    assert listed[0]["health"]["status"] == "not_running"
    assert listed[0]["report_card"] is None
    one = client.get(f"/api/v1/scorecards/{s['id']}", headers=auth)
    assert one.status_code == 200
    missing = client.get(f"/api/v1/scorecards/{uuid.uuid4()}", headers=auth)
    assert missing.status_code == 404


def test_backtests_carry_a_report_card(client: TestClient, auth: dict) -> None:
    client.get("/api/v1/watchlists", headers=auth)
    body = {"config": {}, "start": "2024-10-01", "end": "2025-10-28"}
    run = client.post("/api/v1/backtests", json=body, headers=auth).json()
    assert run["report_card"]["grade"] in "ABCDF"
    assert len(run["report_card"]["checks"]) == 5
    listed = client.get("/api/v1/backtests", headers=auth).json()
    assert listed[0]["grade"] == run["report_card"]["grade"]


def test_losing_to_the_benchmark_caps_the_grade() -> None:
    card = grade(
        results(metrics(0.3, dd=-0.1), SPY, metrics(0.2, cagr=0.06), metrics(0.05, cagr=0.05))
    )
    assert card is not None
    assert card.score >= 70
    assert card.grade == "C"
    assert "holding SPY did better" in card.summary
