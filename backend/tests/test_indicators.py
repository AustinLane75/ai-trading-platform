import pandas as pd
import pytest

from app.modules.market_data.indicators import add_indicators, atr, ema, macd, rsi, sma


def series(values: list[float]) -> pd.Series:
    return pd.Series(values, dtype=float)


def test_sma_is_plain_mean_and_waits_for_full_window() -> None:
    result = sma(series([1, 2, 3, 4, 5]), 3)
    assert result.isna().tolist() == [True, True, False, False, False]
    assert result.tolist()[2:] == [2.0, 3.0, 4.0]


def test_ema_matches_hand_calculation() -> None:
    # span 3 -> alpha 0.5, seeded with the first value.
    result = ema(series([2, 4, 6, 8]), 3)
    assert result.iloc[-1] == pytest.approx(0.5 * 8 + 0.5 * (0.5 * 6 + 0.5 * (0.5 * 4 + 0.5 * 2)))


def test_rsi_extremes_and_flat_market() -> None:
    assert rsi(series(list(range(1, 40))), 14).iloc[-1] == pytest.approx(100.0)
    assert rsi(series(list(range(40, 1, -1))), 14).iloc[-1] == pytest.approx(0.0)
    assert rsi(series([10.0] * 40), 14).iloc[-1] == pytest.approx(50.0)


def test_rsi_alternating_equal_moves_is_near_50() -> None:
    values = [10 + (1 if i % 2 else 0) for i in range(200)]
    assert rsi(series(values), 14).iloc[-1] == pytest.approx(50.0, abs=5)


def test_macd_of_constant_prices_is_zero() -> None:
    result = macd(series([50.0] * 60))
    assert result.iloc[-1].abs().max() == pytest.approx(0.0)


def test_atr_of_constant_range_equals_range() -> None:
    n = 40
    result = atr(series([11.0] * n), series([9.0] * n), series([10.0] * n), 14)
    assert result.iloc[-1] == pytest.approx(2.0)


def test_indicators_never_use_future_rows() -> None:
    """Changing the last price must not change any earlier indicator value."""
    closes = [100 + i + (i % 7) for i in range(260)]
    frame = pd.DataFrame(
        {
            "open": closes,
            "high": [c + 1 for c in closes],
            "low": [c - 1 for c in closes],
            "close": closes,
        }
    )
    before = add_indicators(frame)
    frame.loc[frame.index[-1], ["close", "high", "low"]] = [500, 501, 499]
    after = add_indicators(frame)
    pd.testing.assert_frame_equal(before.iloc[:-1], after.iloc[:-1], check_exact=False)
