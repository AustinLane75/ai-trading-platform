"""Background worker: runs scheduled jobs. Start with `python -m app.worker`.

Phase 2 has one job: keep daily bars for every watchlist symbol up to date.
Later phases add strategy evaluation and order execution here; the API process
never trades.
"""

import logging

from apscheduler.schedulers.blocking import BlockingScheduler
from apscheduler.triggers.cron import CronTrigger

from app.core.config import get_settings
from app.core.db import SessionLocal
from app.core.logging import configure_logging
from app.modules.broker.client import BrokerError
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


def build_scheduler() -> BlockingScheduler:
    scheduler = BlockingScheduler(timezone=MARKET_TZ)
    # 4:30 PM New York time on weekdays: after the close, so today's bar is final.
    scheduler.add_job(
        sync_watchlist_bars,
        CronTrigger(day_of_week="mon-fri", hour=16, minute=30, timezone=MARKET_TZ),
        id="sync_watchlist_bars",
        coalesce=True,
        max_instances=1,
    )
    return scheduler


def main() -> None:
    settings = get_settings()
    configure_logging(settings.log_level)
    log.info("Worker starting: trading_mode=%s", settings.trading_mode)
    sync_watchlist_bars()  # catch up immediately on start
    build_scheduler().start()


if __name__ == "__main__":
    main()
