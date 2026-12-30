"""Run a backtest: make sure history is downloaded, replay the rules over three
back-to-back periods and the whole range, compare with SPY, and save the result."""

import logging
import uuid
from dataclasses import replace
from datetime import UTC, date, datetime, timedelta

import pandas as pd
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.modules.backtest import metrics
from app.modules.backtest.engine import Costs, SimResult, buy_and_hold, simulate
from app.modules.backtest.models import BacktestRun
from app.modules.backtest.schemas import (
    EARLIEST,
    BacktestOut,
    BacktestRequest,
    BacktestResults,
    BacktestSummary,
    EquityPoint,
    Metrics,
    Segment,
    TradeOut,
)
from app.modules.market_data.client import MarketDataClient
from app.modules.market_data.models import Bar
from app.modules.market_data.service import DAILY, load_bars, sync_daily_bars
from app.modules.risk import service as risk_service
from app.modules.scorecard.grade import grade
from app.modules.strategies import service as strategies
from app.modules.strategies.schemas import StrategyConfig
from app.modules.watchlists.service import user_symbols

log = logging.getLogger(__name__)

BENCHMARK = "SPY"
# Indicators need history before the first test day (the 200-day average, etc).
WARMUP = timedelta(days=450)
# Train / validation / out-of-sample, by share of trading days.
SPLITS = (
    ("train", "Train", 0.6),
    ("validation", "Validation", 0.2),
    ("test", "Out-of-sample", 0.2),
)
MAX_CHART_POINTS = 600

NOTES = [
    "Orders fill at the next day's open after a signal, plus slippage on every fill.",
    "Prices are adjusted for splits and dividends, so dividends count as returns.",
    "Survivorship bias: the test uses today's watchlist. Companies that were delisted or "
    "fell out of favor since then are missing, which tends to make results look better.",
    "Each period starts again with the same cash, so they can be compared side by side.",
]


class NotFoundError(Exception):
    pass


class NoDataError(Exception):
    pass


def ensure_history(
    db: Session, client: MarketDataClient | None, symbols: list[str], start: date
) -> None:
    """Download older bars if the cache doesn't reach back far enough."""
    if client is None:
        return
    want = max(datetime.combine(start, datetime.min.time(), UTC) - WARMUP,
               datetime.combine(EARLIEST, datetime.min.time(), UTC))  # fmt: skip
    earliest = dict(
        db.execute(
            select(Bar.symbol, func.min(Bar.ts))
            .where(Bar.symbol.in_(symbols), Bar.timeframe == DAILY)
            .group_by(Bar.symbol)
        ).all()
    )
    short = [s for s in symbols if s not in earliest or earliest[s] > want + timedelta(days=10)]
    if short:
        log.info("Downloading history from %s for %s", want.date(), short)
        sync_daily_bars(db, client, short, start=want)


def _segments(calendar: list[date]) -> list[tuple[str, str, date, date]]:
    out, i = [], 0
    for n, (name, label, share) in enumerate(SPLITS):
        j = len(calendar) if n == len(SPLITS) - 1 else i + round(len(calendar) * share)
        if j > i:
            out.append((name, label, calendar[i], calendar[j - 1]))
        i = j
    return out


def _metrics(sim: SimResult | None, equity: pd.Series, cash: float) -> Metrics:
    values = metrics.equity_metrics(equity, cash)
    if sim is not None:
        values |= metrics.trade_metrics(sim.trades, sim.invested)
    return Metrics(**values)


def _downsample(series: pd.Series) -> pd.Series:
    if len(series) <= MAX_CHART_POINTS:
        return series
    step = len(series) / MAX_CHART_POINTS
    keep = sorted({int(i * step) for i in range(MAX_CHART_POINTS)} | {len(series) - 1})
    return series.iloc[keep]


def run(
    db: Session, client: MarketDataClient | None, user_id: uuid.UUID, req: BacktestRequest
) -> BacktestRun:
    strategy_id = version_id = None
    if req.strategy_id is not None:
        strategy = strategies.get_for_user(db, user_id, req.strategy_id)  # raises NotFound
        config: StrategyConfig = strategies.config_of(strategy)
        name, strategy_id, version_id = strategy.name, strategy.id, strategy.current_version_id
    else:
        assert req.config is not None  # noqa: S101 - validated
        config = req.config
        name = req.name or (
            "Trend pullback (default rules)" if config == StrategyConfig() else "Unsaved rules"
        )

    symbols = user_symbols(db, user_id)
    ensure_history(db, client, sorted(set(symbols) | {BENCHMARK}), req.start)
    frames = {s: load_bars(db, s) for s in sorted(set(symbols) | {BENCHMARK})}
    universe = {s: frames[s] for s in symbols if not frames[s].empty}
    if not universe:
        raise NoDataError("No price history yet. Connect Alpaca or use Sync prices on the Scanner.")

    limits = risk_service.to_limits(risk_service.get_settings_row(db, user_id))
    # Your real limits apply, but the kill switch is about today, not history.
    limits = replace(limits, trading_enabled=True)
    costs = Costs(req.slippage_bps, req.commission_per_share)
    cash = req.initial_cash

    full = simulate(config, universe, req.start, req.end, cash, limits, costs)
    if full.equity.empty:
        raise NoDataError("No price history in that date range.")
    calendar = list(full.equity.index)
    bench_frame = frames[BENCHMARK]

    def bench(start: date, end: date) -> pd.Series:
        return (
            buy_and_hold(bench_frame, start, end, cash, costs)
            if not bench_frame.empty
            else (pd.Series(dtype=float))
        )

    segments = []
    for key, label, start, end in [("full", "Whole period", calendar[0], calendar[-1])] + _segments(
        calendar
    ):
        sim = full if key == "full" else simulate(config, universe, start, end, cash, limits, costs)
        segments.append(
            Segment(
                name=key,
                label=label,
                start=start,
                end=end,
                strategy=_metrics(sim, sim.equity, cash),
                benchmark=_metrics(None, bench(start, end), cash),
                signals=sim.signals,
                rejected=sim.rejected,
            )
        )

    bench_full = bench(calendar[0], calendar[-1])
    chart = _downsample(full.equity)
    first_bars = [f.index[0] for f in universe.values()]
    results = BacktestResults(
        segments=segments,
        equity=[
            EquityPoint(
                date=d,
                strategy=round(float(v), 2),
                benchmark=round(float(bench_full[d]), 2) if d in bench_full.index else None,
            )
            for d, v in chart.items()
        ],
        trades=[TradeOut(**t.__dict__) for t in full.trades][-2000:],
        symbols=sorted(universe),
        symbols_without_data=sorted(set(symbols) - set(universe)),
        first_bar=min(first_bars).date() if first_bars else None,
        last_bar=calendar[-1],
        benchmark_symbol=BENCHMARK,
        notes=NOTES,
    )
    run_row = BacktestRun(
        user_id=user_id,
        strategy_id=strategy_id,
        strategy_version_id=version_id,
        name=name,
        config=config.model_dump(mode="json"),
        params={
            "start": req.start.isoformat(),
            "end": req.end.isoformat(),
            "initial_cash": cash,
            "slippage_bps": req.slippage_bps,
            "commission_per_share": req.commission_per_share,
            "risk_limits": {
                "max_position_pct": limits.max_position_pct,
                "max_exposure_pct": limits.max_exposure_pct,
                "max_daily_loss_pct": limits.max_daily_loss_pct,
                "max_open_positions": limits.max_open_positions,
            },
        },
        results=results.model_dump(mode="json"),
    )
    db.add(run_row)
    db.commit()
    return run_row


def to_out(row: BacktestRun) -> BacktestOut:
    results = BacktestResults.model_validate(row.results)
    return BacktestOut(
        id=row.id,
        name=row.name,
        strategy_id=row.strategy_id,
        config=StrategyConfig.model_validate(row.config),
        params=row.params,
        results=results,
        report_card=grade(results),
        created_at=row.created_at,
    )


def to_summary(row: BacktestRun) -> BacktestSummary:
    full = row.results["segments"][0]
    return BacktestSummary(
        id=row.id,
        name=row.name,
        strategy_id=row.strategy_id,
        start=date.fromisoformat(row.params["start"]),
        end=date.fromisoformat(row.params["end"]),
        total_return=full["strategy"]["total_return"],
        benchmark_return=full["benchmark"]["total_return"],
        grade=(
            card.grade if (card := grade(BacktestResults.model_validate(row.results))) else None
        ),
        created_at=row.created_at,
    )


def list_for_user(db: Session, user_id: uuid.UUID) -> list[BacktestRun]:
    return list(
        db.scalars(
            select(BacktestRun)
            .where(BacktestRun.user_id == user_id)
            .order_by(BacktestRun.created_at.desc())
            .limit(50)
        )
    )


def get_for_user(db: Session, user_id: uuid.UUID, run_id: uuid.UUID) -> BacktestRun:
    row = db.scalar(
        select(BacktestRun).where(BacktestRun.id == run_id, BacktestRun.user_id == user_id)
    )
    if row is None:
        raise NotFoundError
    return row


def delete(db: Session, user_id: uuid.UUID, run_id: uuid.UUID) -> None:
    db.delete(get_for_user(db, user_id, run_id))
    db.commit()
