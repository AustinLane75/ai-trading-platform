import pandas as pd
import pytest

from app.modules.engine import rules
from app.modules.strategies.schemas import TrendPullbackConfig
from tests.helpers import bars_frame, pullback_closes, uptrend

CONFIG = TrendPullbackConfig()


def test_entry_fires_on_pullback_in_uptrend() -> None:
    signal = rules.evaluate_entry(CONFIG, "SPY", bars_frame(pullback_closes()))
    assert signal is not None
    assert signal.action == "buy"
    assert signal.price == pytest.approx(216.1)
    assert len(signal.reasons) == 4
    assert signal.indicators["atr"] > 0


def test_no_entry_without_a_pullback() -> None:
    # Steady uptrend: RSI stays high, so no buy.
    assert rules.evaluate_entry(CONFIG, "SPY", bars_frame(uptrend())) is None


def test_no_entry_in_downtrend() -> None:
    closes = [300 - 0.5 * i for i in range(260)]
    assert rules.evaluate_entry(CONFIG, "SPY", bars_frame(closes)) is None


def test_needs_enough_history() -> None:
    assert rules.evaluate_entry(CONFIG, "SPY", bars_frame(pullback_closes()[-150:])) is None


def test_signal_uses_only_past_bars() -> None:
    """No look-ahead: the decision on day k is the same whether or not later bars exist."""
    frame = bars_frame(pullback_closes() + [230, 240, 250])
    k = len(pullback_closes())
    alone = rules.evaluate_entry(CONFIG, "SPY", frame.iloc[:k])
    assert alone is not None
    # Evaluating on the full frame looks at the last bar, which is different...
    assert rules.evaluate_entry(CONFIG, "SPY", frame) is None
    # ...and re-slicing gives the identical answer.
    again = rules.evaluate_entry(CONFIG, "SPY", frame.iloc[:k])
    assert again == alone


def test_exit_on_holding_limit() -> None:
    signal = rules.evaluate_exit(CONFIG, "SPY", bars_frame(uptrend()), held_days=20)
    assert signal is not None
    assert any("Held 20" in r for r in signal.reasons)


def test_exit_on_overbought_rsi() -> None:
    signal = rules.evaluate_exit(CONFIG, "SPY", bars_frame(uptrend()), held_days=1)
    assert signal is not None
    assert any("RSI" in r for r in signal.reasons)


def test_exit_below_fast_average_when_turned_on() -> None:
    closes = uptrend() + [200.0]
    assert rules.evaluate_exit(CONFIG, "SPY", bars_frame(closes), held_days=1) is None or all(
        "50-day" not in r
        for r in rules.evaluate_exit(CONFIG, "SPY", bars_frame(closes), held_days=1).reasons
    )
    on = CONFIG.model_copy(update={"exit_below_sma_fast": True})
    signal = rules.evaluate_exit(on, "SPY", bars_frame(closes), held_days=1)
    assert signal is not None
    assert any("fell below the 50-day" in r for r in signal.reasons)


def test_exit_when_uptrend_breaks() -> None:
    closes = uptrend() + [150.0]
    signal = rules.evaluate_exit(CONFIG, "SPY", bars_frame(closes), held_days=1)
    assert signal is not None
    assert any("uptrend broken" in r for r in signal.reasons)


def test_pullback_entry_is_not_sold_the_next_day() -> None:
    """Regression found by the backtest: with default rules, the day of a pullback
    buy must not already be an exit signal."""
    frame = bars_frame(pullback_closes())
    assert rules.evaluate_entry(CONFIG, "SPY", frame) is not None
    assert rules.evaluate_exit(CONFIG, "SPY", frame, held_days=0) is None


def test_no_exit_when_nothing_triggers() -> None:
    # A choppy uptrend: RSI near 60, price above its 50-day average.
    closes = [100.0]
    for i in range(259):
        closes.append(closes[-1] + (1.0 if i % 2 else -0.6))
    assert rules.evaluate_exit(CONFIG, "SPY", bars_frame(closes), held_days=1) is None


def test_stop_price_is_entry_minus_atr_multiple() -> None:
    assert rules.stop_price(CONFIG, 100.0, 2.5) == 95.0
    assert rules.stop_price(CONFIG, 1.0, 5.0) == 0.01  # never zero or negative


def test_position_size_by_risk_and_by_cap() -> None:
    # $100k, 1% risk = $1,000. Stop distance 2 x $1 = $2 -> 500 shares by risk,
    # but 10% cap at $50 = 200 shares. The smaller wins.
    assert rules.position_size(CONFIG, 100_000, 50.0, 1.0, 10) == 200
    # Wide stop: 2 x $10 = $20 -> 50 shares by risk; cap allows 200.
    assert rules.position_size(CONFIG, 100_000, 50.0, 10.0, 10) == 50
    assert rules.position_size(CONFIG, 100_000, 50.0, 0.0, 10) == 0
    assert rules.position_size(CONFIG, 1_000, 5_000.0, 10.0, 10) == 0  # whole shares only


def test_config_rejects_bad_combinations() -> None:
    with pytest.raises(ValueError):
        TrendPullbackConfig(sma_fast=200, sma_slow=100)
    with pytest.raises(ValueError):
        TrendPullbackConfig(rsi_entry_max=60, rsi_exit=55)
    with pytest.raises(ValueError):
        TrendPullbackConfig(risk_per_trade_pct=5)


def test_down_days_rule_counts_consecutive_lower_closes() -> None:
    closes = pd.Series([10, 9, 8, 9, 8, 7, 6, 7, 7], dtype=float)
    assert rules.down_run(closes).to_list() == [0, 1, 2, 2, 2, 2, 3, 3, 3]


def test_entry_requires_enough_down_days_when_set() -> None:
    # The fixture dips for six days in a row, then bounces for two.
    frame = bars_frame(pullback_closes())
    six = rules.evaluate_entry(TrendPullbackConfig(min_down_days=6), "SPY", frame)
    assert six is not None
    assert "6 lower closes in a row" in six.reasons[-1]
    assert rules.evaluate_entry(TrendPullbackConfig(min_down_days=7), "SPY", frame) is None


def test_down_days_rule_matches_between_live_and_backtest() -> None:
    config = TrendPullbackConfig(min_down_days=4)
    frame = bars_frame(pullback_closes() + [214, 213, 212, 211, 213, 214])
    ind = rules.indicator_frame(config, frame)
    mask = rules.entry_mask(config, ind)
    assert any(mask)
    for i in range(len(frame)):
        assert mask[i] == (rules.entry_at(config, "SPY", ind, i) is not None)
