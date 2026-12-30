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

Every job that talks to Alpaca runs once per connected user, with that user's own
keys (app.modules.broker.connections). One user's Alpaca error never stops the others.
"""

import logging
from collections.abc import Callable
from datetime import datetime
from uuid import UUID
from zoneinfo import ZoneInfo

from apscheduler.schedulers.blocking import BlockingScheduler
from apscheduler.triggers.cron import CronTrigger
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.db import SessionLocal
from app.core.logging import configure_logging
from app.modules.ai import briefing, coach
from app.modules.ai.client import AIError, get_ai_client
from app.modules.ai.service import DailyLimitError
from app.modules.auth.models import User
from app.modules.broker.client import BrokerError, BrokerNotConfiguredError
from app.modules.broker.connections import (
    broker_for,
    connected_user_ids,
    market_data_for,
    news_for,
)
from app.modules.execution import service as execution
from app.modules.market_data.service import sync_daily_bars
from app.modules.news.service import sync_news
from app.modules.watchlists.service import user_symbols

log = logging.getLogger("worker")

MARKET_TZ = "America/New_York"


def _optional[T](get: Callable[[Session, UUID], T], db: Session, user_id: UUID) -> T | None:
    try:
        return get(db, user_id)
    except BrokerNotConfiguredError:
        return None


def sync_watchlist_bars() -> None:
    """Download daily bars for each connected user's watchlist, with their own keys."""
    done: set[str] = set()
    with SessionLocal() as db:
        users = connected_user_ids(db)
        if not users:
            log.warning("Skipping bar sync: no one has connected Alpaca yet")
            return
        for user_id in users:
            symbols = [s for s in user_symbols(db, user_id) if s not in done]
            if not symbols:
                continue
            try:
                result = sync_daily_bars(db, market_data_for(db, user_id), symbols)
            except (BrokerError, BrokerNotConfiguredError) as exc:
                # Skip this user rather than guess; the next scheduled run tries again.
                db.rollback()
                log.error("Bar sync for user %s failed: %s", user_id, exc)
                continue
            done.update(symbols)
            log.info("Bar sync for user %s: %s", user_id, result.model_dump())


def evaluate_strategies() -> None:
    with SessionLocal() as db:
        result = execution.evaluate(db)
    log.info("Evaluated strategies: %d new decisions", result.created)


def sync_watchlist_news() -> None:
    """Fetch recent headlines for each connected user's watchlist. Free with Alpaca."""
    done: set[str] = set()
    with SessionLocal() as db:
        users = connected_user_ids(db)
        if not users:
            log.warning("Skipping news sync: no one has connected Alpaca yet")
            return
        for user_id in users:
            symbols = [s for s in user_symbols(db, user_id) if s not in done]
            if not symbols:
                continue
            try:
                result = sync_news(db, news_for(db, user_id), symbols)
            except (BrokerError, BrokerNotConfiguredError) as exc:
                db.rollback()
                log.error("News sync for user %s failed: %s", user_id, exc)
                continue
            done.update(symbols)
            log.info("News sync for user %s: %s", user_id, result.model_dump())


def write_briefings() -> None:
    """One AI briefing per user per weekday. Skipped without an OpenAI key."""
    if not get_settings().openai_configured:
        log.info("Skipping briefings: OPENAI_API_KEY is not set")
        return
    ai = get_ai_client()
    with SessionLocal() as db:
        for user_id in db.scalars(select(User.id)).all():
            try:
                # News was synced just before, so don't fetch again per user.
                briefing.generate(db, ai, _optional(broker_for, db, user_id), None, user_id)
            except (AIError, DailyLimitError) as exc:
                db.rollback()
                log.error("Briefing for user %s skipped: %r", user_id, exc)
    log.info("Briefings written")


def write_coach_reviews() -> None:
    """The weekly coach review, for each user whose review is due."""
    if not get_settings().openai_configured:
        return
    ai = get_ai_client()
    with SessionLocal() as db:
        for user_id in db.scalars(select(User.id)).all():
            try:
                period_end = coach.due(db, user_id)
                if period_end is None:
                    continue
                coach.generate(db, ai, _optional(broker_for, db, user_id), user_id, period_end)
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
    """For each connected user: reconcile, execute, reconcile, in their own account.
    Does nothing while the market is closed."""
    with SessionLocal() as db:
        users = connected_user_ids(db)
        if not users:
            log.warning("Skipping trade run: no one has connected Alpaca yet")
            return
        for user_id in users:
            try:
                broker = broker_for(db, user_id)
                if not broker.get_clock().is_open:
                    return  # the same clock for everyone
                execution.reconcile(db, broker, user_id)
                result = execution.execute(db, broker, user_id)
                execution.reconcile(db, broker, user_id)
            except (BrokerError, BrokerNotConfiguredError) as exc:
                db.rollback()
                log.error("Trade run for user %s stopped, Alpaca error: %s", user_id, exc)
                continue
            log.info("Trade run for user %s: %s", user_id, result)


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
