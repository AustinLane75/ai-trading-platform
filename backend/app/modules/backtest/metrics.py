"""Performance numbers for a backtest. Daily data, 252 trading days a year,
no risk-free rate (Sharpe uses raw daily returns, which slightly flatters it)."""

import math

import pandas as pd

from app.modules.backtest.engine import Trade

TRADING_DAYS = 252


def _r(value: float, digits: int = 4) -> float | None:
    return None if value is None or math.isnan(value) or math.isinf(value) else round(value, digits)


def equity_metrics(equity: pd.Series, initial: float) -> dict[str, float | None]:
    if equity.empty:
        return {"total_return": None, "cagr": None, "max_drawdown": None, "volatility": None,
                "sharpe": None}  # fmt: skip
    final = float(equity.iloc[-1])
    days = (equity.index[-1] - equity.index[0]).days or 1
    years = days / 365.25
    returns = pd.concat([pd.Series([initial]), equity.reset_index(drop=True)]).pct_change().dropna()
    std = float(returns.std())
    peak = equity.cummax()
    drawdown = float(((equity - peak) / peak).min())
    return {
        "total_return": _r(final / initial - 1),
        "cagr": _r((final / initial) ** (1 / years) - 1) if final > 0 and years > 0 else None,
        "max_drawdown": _r(drawdown),
        "volatility": _r(std * math.sqrt(TRADING_DAYS)),
        "sharpe": _r(float(returns.mean()) / std * math.sqrt(TRADING_DAYS), 2) if std else None,
    }


def trade_metrics(trades: list[Trade], invested: pd.Series) -> dict[str, float | int | None]:
    closed = [t for t in trades if not t.open_at_end]
    wins = [t.pnl for t in closed if t.pnl > 0]
    losses = [t.pnl for t in closed if t.pnl <= 0]
    gross_loss = -sum(losses)
    return {
        "trades": len(closed),
        "open_at_end": len(trades) - len(closed),
        "win_rate": _r(len(wins) / len(closed)) if closed else None,
        "avg_win": _r(sum(wins) / len(wins), 2) if wins else None,
        "avg_loss": _r(sum(losses) / len(losses), 2) if losses else None,
        "profit_factor": _r(sum(wins) / gross_loss, 2) if gross_loss > 0 else None,
        "avg_holding_days": _r(sum(t.held_days for t in closed) / len(closed), 1)
        if closed
        else None,
        "time_invested": _r(float((invested > 0).mean())) if not invested.empty else None,
    }
