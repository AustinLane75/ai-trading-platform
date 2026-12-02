"""Technical indicators, as pure functions on pandas Series.

Each function only looks at the current and earlier rows, never later ones, so
using these in a backtest cannot leak future prices (no look-ahead bias).
RSI and ATR use Wilder's smoothing, the standard definition.
"""

import pandas as pd


def sma(close: pd.Series, period: int) -> pd.Series:
    """Simple moving average: the plain mean of the last `period` closes."""
    return close.rolling(period, min_periods=period).mean()


def ema(close: pd.Series, period: int) -> pd.Series:
    """Exponential moving average: recent closes weigh more."""
    return close.ewm(span=period, adjust=False, min_periods=period).mean()


def rsi(close: pd.Series, period: int = 14) -> pd.Series:
    """Relative Strength Index, 0 to 100. Above 70 often reads as overbought, below 30 oversold."""
    change = close.diff()
    gain = change.clip(lower=0)
    loss = -change.clip(upper=0)
    avg_gain = gain.ewm(alpha=1 / period, adjust=False, min_periods=period).mean()
    avg_loss = loss.ewm(alpha=1 / period, adjust=False, min_periods=period).mean()
    total = avg_gain + avg_loss
    # 100 * gain share of total movement; 50 when the price did not move at all.
    return (100 * avg_gain / total).where(total != 0, 50.0)


def macd(close: pd.Series, fast: int = 12, slow: int = 26, signal: int = 9) -> pd.DataFrame:
    """MACD line (fast EMA minus slow EMA), its signal line, and the histogram between them."""
    line = ema(close, fast) - ema(close, slow)
    signal_line = line.ewm(span=signal, adjust=False, min_periods=signal).mean()
    return pd.DataFrame({"macd": line, "macd_signal": signal_line, "macd_hist": line - signal_line})


def atr(high: pd.Series, low: pd.Series, close: pd.Series, period: int = 14) -> pd.Series:
    """Average True Range: typical daily price movement, used later for stop-loss distance."""
    previous_close = close.shift(1)
    true_range = pd.concat(
        [high - low, (high - previous_close).abs(), (low - previous_close).abs()], axis=1
    ).max(axis=1)
    return true_range.ewm(alpha=1 / period, adjust=False, min_periods=period).mean()


def add_indicators(bars: pd.DataFrame) -> pd.DataFrame:
    """Return a copy of daily bars (open/high/low/close columns) with indicator columns."""
    out = bars.copy()
    close = out["close"]
    out["sma_50"] = sma(close, 50)
    out["sma_200"] = sma(close, 200)
    out["ema_20"] = ema(close, 20)
    out["rsi_14"] = rsi(close, 14)
    out = out.join(macd(close))
    out["atr_14"] = atr(out["high"], out["low"], close, 14)
    return out
