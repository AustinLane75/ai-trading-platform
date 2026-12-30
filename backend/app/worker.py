"""Background worker: runs scheduled jobs. Start with `python -m app.worker`.

The API process never trades. Only this worker places orders, and only after
the risk engine approves them. Times are New York time, weekdays only
unless noted.

  4:30 PM  after_close: download today's final daily bars, then run every
           strategy on them and store pending decisions. No orders.
           Then fetch news and write each user's daily AI briefing.
  every 5 min, 9:30 AM - 4:00 PM  trade: if Alpaca says the market is open,
           reconcile order status, send pending decisions through the risk
           engine to Alpaca, then reconcile again.
  every 30 min, 7 AM - 6 PM  news: fetch headlines for watchlist symbols.

Every hour, every day  coach: write the weekly review once it is due (Sunday 5 PM).
           Checking hourly means a computer that was asleep on Sunday catches up.
"""

import logging
from datetime import datetime
from zoneinfo import ZoneInfo

from apscheduler.schedulers.blocking import BlockingScheduler
from apscheduler.triggers.cron import CronTrigger
from sqlalchemy import select

from app.core.config import get_settings
from app.core.db import SessionLocal
from app.core.logging import configure_logging
from app.modules.ai import briefing, coach
from app.modules.ai.client import AIError, get_ai_client
from app.modules.ai.service import DailyLimitError
from app.modules.auth.models import User
from app.modules.broker.client import BrokerError, get_broker
from app.modules.execution import service as execution
from app.modules.market_data.client import get_market_data
from app.modules.market_data.service import sync_daily_bars
from app.modules.news.client import get_optional_news_client
from app.modules.news.service import sync_news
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


def sync_watchlist_news() -> None:
    """Fetch recent headlines for every watchlist symbol. Free with Alpaca."""
    client = get_optional_news_client()
    if client is None:
        log.warning("Skipping news sync: Alpaca keys are not set")
        return
    with SessionLocal() as db:
        symbols = all_symbols(db)
        if not symbols:
            return
        try:
            result = sync_news(db, client, symbols)
        except BrokerError as exc:
            log.error("News sync failed: %s", exc)
            return
    log.info("News sync done: %s", result.model_dump())


def write_briefings() -> None:
    """One AI briefing per user per weekday. Skipped without an OpenAI key."""
    if not get_settings().openai_configured:
        log.info("Skipping briefings: OPENAI_API_KEY is not set")
        return
    ai = get_ai_client()
    try:
        broker = get_broker()
    except Exception:  # BrokerNotConfiguredError
        broker = None
    with SessionLocal() as db:
        for user_id in db.scalars(select(User.id)).all():
            try:
                # News was synced just before, so don't fetch again per user.
                briefing.generate(db, ai, broker, None, user_id)
            except (AIError, DailyLimitError) as exc:
                db.rollback()
                log.error("Briefing for user %s skipped: %r", user_id, exc)
    log.info("Briefings written")


def write_coach_reviews() -> None:
    """The weekly coach review, for each user whose review is due."""
    if not get_settings().openai_configured:
        return
    ai = get_ai_client()
    try:
        broker = get_broker()
    except Exception:  # BrokerNotConfiguredError
        broker = None
    with SessionLocal() as db:
        for user_id in db.scalars(select(User.id)).all():
            try:
                period_end = coach.due(db, user_id)
                if period_end is None:
                    continue
                coach.generate(db, ai, broker, user_id, period_end)
                log.info("Weekly review written for user %s", user_id)
            except Exception as exc:  # advice must never disturb the trading jobs
                db.rollback()
                log.error("Weekly review for user %s skipped: %r", user_id, exc)


def after_close() -> None:
    sync_watchlist_bars()
    evaluate_strategies()
    sync_watchlist_news()
    write_briefings()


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
    scheduler.add_job(
        sync_watchlist_news,
        CronTrigger(day_of_week="mon-fri", hour="7-17", minute="*/30", timezone=MARKET_TZ),
        id="news",
        coalesce=True,
        max_instances=1,
    )
    scheduler.add_job(
        write_coach_reviews,
        CronTrigger(minute=5, timezone=MARKET_TZ),
        id="coach",
        # Also check right away, in case the computer was off on Sunday.
        next_run_time=datetime.now(ZoneInfo(MARKET_TZ)),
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
