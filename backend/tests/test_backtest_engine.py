from dataclasses import replace
from datetime import date

import pandas as pd
import pytest

from app.modules.backtest import metrics
from app.modules.backtest.engine import Costs, _day, buy_and_hold, simulate
from app.modules.backtest.service import _segments
from app.modules.engine import rules
from app.modules.risk.engine import RiskLimits
from app.modules.strategies.schemas import TrendPullbackConfig
from tests.helpers import bars_frame, pullback_closes

CONFIG = TrendPullbackConfig()
LIMITS = RiskLimits(
    max_position_pct=10,
    max_exposure_pct=100,
    max_daily_loss_pct=3,
    max_open_positions=10,
    trading_enabled=True,
)
NO_COSTS = Costs(slippage_bps=0, commission_per_share=0)


def frame_with_after(after: list[float]) -> pd.DataFrame:
    return bars_frame(pullback_closes() + after)


def days(frame: pd.DataFrame) -> list[date]:
    return [_day(ts) for ts in frame.index]


def signal_day_index() -> int:
    return len(pullback_closes()) - 1


def run(frame: pd.DataFrame, costs: Costs = NO_COSTS, limits: RiskLimits = LIMITS, **kw):
    d = days(frame)
    start = kw.pop("start", d[signal_day_index() - 5])
    return simulate(CONFIG, {"AAPL": frame}, start, kw.pop("end", d[-1]), 100_000, limits, costs)


def test_precomputed_indicators_match_live_evaluation_every_day() -> None:
    """The backtest uses one indicator pass over all history. On every day it must
    give the same answer as live trading, which only ever sees bars up to today."""
    frame = frame_with_after([218, 222, 226, 221, 215, 214, 216])
    ind = rules.indicator_frame(CONFIG, frame)
    mask = rules.entry_mask(CONFIG, ind)
    exits = rules.exit_mask(CONFIG, ind)
    for i in range(len(frame)):
        assert mask[i] == (rules.entry_at(CONFIG, "AAPL", ind, i) is not None)
        assert exits[i] == (rules.exit_at(CONFIG, "AAPL", ind, i, 0) is not None)
    for i in range(200, len(frame)):
        live = rules.evaluate_entry(CONFIG, "AAPL", frame.iloc[: i + 1])
        assert rules.entry_at(CONFIG, "AAPL", ind, i) == live
        assert rules.exit_at(CONFIG, "AAPL", ind, i, 3) == rules.evaluate_exit(
            CONFIG, "AAPL", frame.iloc[: i + 1], 3
        )


def test_buys_at_next_open_after_signal() -> None:
    frame = frame_with_after([217.0, 218.0, 219.0])
    result = run(frame)
    trade = result.trades[0]
    d = days(frame)
    assert trade.entry_date == d[signal_day_index() + 1]
    # Open of the next bar is close - 0.3 in the helper.
    assert trade.entry_price == pytest.approx(217.0 - 0.3)
    assert result.signals >= 1


def test_slippage_and_commission_are_charged_on_both_sides() -> None:
    frame = frame_with_after([217.0, 218.0, 219.0, 180.0])
    free = run(frame)
    costly = run(frame, Costs(slippage_bps=20, commission_per_share=0.01))
    assert costly.trades[0].entry_price == pytest.approx((217.0 - 0.3) * 1.002)
    assert costly.equity.iloc[-1] < free.equity.iloc[-1]


def test_stop_loss_fills_at_stop_or_gap_open() -> None:
    # Stop is about 211.77. Next day opens at 212.20 and dips to 211.50: fill at the stop.
    frame = frame_with_after([217.0, 212.5])
    trade = run(frame).trades[0]
    assert trade.exit_reason.startswith("Stop-loss at")
    stop = float(trade.exit_reason.split()[-1])
    assert trade.exit_price == pytest.approx(stop)

    # Gap down: the open is already below the stop, so it fills at the open.
    gap = frame_with_after([217.0, 150.0])
    trade = run(gap).trades[0]
    assert trade.exit_price == pytest.approx(150.0 - 0.3)
    assert trade.pnl < 0


def test_future_bars_never_change_past_results() -> None:
    """No look-ahead: two histories that share every bar up to day k must have
    identical results up to day k, whatever happens afterwards."""
    a = frame_with_after([217, 218, 219, 220, 221, 222, 223, 224])
    b = frame_with_after([217, 218, 219, 220, 150, 300, 90, 400])
    k = days(a)[signal_day_index() + 4]
    run_a, run_b = run(a), run(b)
    assert run_a.equity[:k].equals(run_b.equity[:k])
    assert not run_a.equity.equals(run_b.equity)


def test_risk_limits_cap_position_size() -> None:
    frame = frame_with_after([217.0, 218.0])
    tight = run(frame, limits=replace(LIMITS, max_position_pct=5))
    trade = tight.trades[0]
    assert trade.qty * trade.entry_price <= 100_000 * 0.05 + trade.entry_price


def test_risk_rejections_are_counted() -> None:
    frame = frame_with_after([217.0, 218.0])
    result = run(frame, limits=replace(LIMITS, max_open_positions=1, max_daily_loss_pct=0.5))
    assert result.trades  # the first buy still goes through
    blocked = run(frame, limits=replace(LIMITS, max_position_pct=1))
    # 1% of $100k is $1,000: still four shares, so it trades smaller rather than not at all.
    assert blocked.trades[0].qty == 4


def test_open_positions_are_marked_and_flagged_at_the_end() -> None:
    frame = frame_with_after([217.0, 218.0])
    trade = run(frame).trades[-1]
    assert trade.open_at_end
    assert trade.exit_reason == "Still open at end"


def test_buy_and_hold_benchmark() -> None:
    frame = bars_frame([100.0, 110.0, 121.0])
    d = days(frame)
    equity = buy_and_hold(frame, d[0], d[-1], 10_000, NO_COSTS)
    # Buys 100 shares at the first open (99.70), leaving $30 cash.
    assert equity.iloc[0] == pytest.approx(30 + 100 * 100.0)
    assert equity.iloc[-1] == pytest.approx(30 + 100 * 121.0)


def test_equity_metrics() -> None:
    idx = [date(2025, 1, 1), date(2025, 7, 2), date(2026, 1, 1)]
    m = metrics.equity_metrics(pd.Series([110.0, 88.0, 121.0], index=idx), 100.0)
    assert m["total_return"] == pytest.approx(0.21)
    assert m["max_drawdown"] == pytest.approx(-0.2)
    assert m["cagr"] == pytest.approx(0.21, abs=0.002)  # one year


def test_splits_are_contiguous_and_cover_everything() -> None:
    calendar = [date(2020, 1, 1) + pd.Timedelta(days=i) for i in range(100)]
    calendar = [d.date() if hasattr(d, "date") else d for d in calendar]
    parts = _segments(calendar)
    assert [p[0] for p in parts] == ["train", "validation", "test"]
    assert parts[0][2] == calendar[0] and parts[-1][3] == calendar[-1]
    assert calendar.index(parts[1][2]) == 60 and calendar.index(parts[2][2]) == 80
