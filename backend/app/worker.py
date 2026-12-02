"""Background worker: runs scheduled jobs. Start with `python -m app.worker`.

The API process never trades. Only this worker places orders, and only after
the risk engine approves them. Times are New York time, weekdays only.

  4:30 PM  after_close: download today's final daily bars, then run every
           strategy on them and store pending decisions. No orders.
  every 5 min, 9:30 AM - 4:00 PM  trade: if Alpaca says the market is open,
           reconcile order status, send pending decisions through the risk
           engine to Alpaca, then reconcile again.
"""

import logging

from apscheduler.schedulers.blocking import BlockingScheduler
from apscheduler.triggers.cron import CronTrigger

from app.core.config import get_settings
from app.core.db import SessionLocal
from app.core.logging import configure_logging
from app.modules.broker.client import BrokerError, get_broker
from app.modules.execution import service as execution
from app.modules.market_data.client import get_market_data
from app.modules.market_data.service import sync_daily_bars
from app.modules.watchlists.service import all_symbols

log = logging.getLogger("worker")

MARKET_TZ = "America/New_York"


def sync_watchlist_bars() -> None:
    """Download daily bars for every symbol on any watchlist."""
    try:
        client = get_market_data()
    except Exception:  # BrokerNotConfiguredError
        log.warning("Skipping bar sync: Alpaca keys are not set")
        return
    with SessionLocal() as db:
        symbols = all_symbols(db)
        if not symbols:
            log.info("Skipping bar sync: no watchlist symbols yet")
            return
        try:
            result = sync_daily_bars(db, client, symbols)
        except BrokerError as exc:
            # Skip this run rather than guess; the next scheduled run tries again.
            log.error("Bar sync failed: %s", exc)
            return
    log.info("Bar sync done: %s", result.model_dump())


def evaluate_strategies() -> None:
    with SessionLocal() as db:
        result = execution.evaluate(db)
    log.info("Evaluated strategies: %d new decisions", result.created)


def after_close() -> None:
    sync_watchlist_bars()
    evaluate_strategies()


def trade() -> None:
    """Reconcile, execute, reconcile. Does nothing while the market is closed."""
    try:
        broker = get_broker()
    except Exception:  # BrokerNotConfiguredError
        log.warning("Skipping trade run: Alpaca keys are not set")
        return
    with SessionLocal() as db:
        try:
            if not broker.get_clock().is_open:
                return
            execution.reconcile(db, broker)
            result = execution.execute(db, broker)
            execution.reconcile(db, broker)
        except BrokerError as exc:
            db.rollback()
            log.error("Trade run stopped, Alpaca error: %s", exc)
            return
    log.info("Trade run: %s", result)


def build_scheduler() -> BlockingScheduler:
    scheduler = BlockingScheduler(timezone=MARKET_TZ)
    # 4:30 PM New York time on weekdays: after the close, so today's bar is final.
    scheduler.add_job(
        after_close,
        CronTrigger(day_of_week="mon-fri", hour=16, minute=30, timezone=MARKET_TZ),
        id="after_close",
        coalesce=True,
        max_instances=1,
    )
    scheduler.add_job(
        trade,
        CronTrigger(day_of_week="mon-fri", hour="9-15", minute="*/5", timezone=MARKET_TZ),
        id="trade",
        coalesce=True,
        max_instances=1,
    )
    return scheduler


def main() -> None:
    settings = get_settings()
    configure_logging(settings.log_level)
    log.info("Worker starting: trading_mode=%s", settings.trading_mode)
    sync_watchlist_bars()  # catch up immediately on start
    trade()  # pick up anything left from before a restart
    build_scheduler().start()


if __name__ == "__main__":
    main()
