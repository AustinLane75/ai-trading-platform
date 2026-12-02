from datetime import UTC, datetime

from apscheduler.triggers.cron import CronTrigger
from sqlalchemy import func, select

from app import worker
from app.core.db import SessionLocal
from app.modules.market_data.fake import FakeMarketData
from app.modules.market_data.models import Bar


def test_sync_job_runs_after_the_close_on_weekdays() -> None:
    (job,) = worker.build_scheduler().get_jobs()
    trigger = job.trigger
    assert isinstance(trigger, CronTrigger)
    friday_evening = datetime(2026, 12, 4, 22, 0, tzinfo=UTC)  # 5 PM New York
    next_run = trigger.get_next_fire_time(None, friday_evening)
    assert next_run.strftime("%a %H:%M") == "Mon 16:30"


def test_sync_job_skips_without_keys(caplog) -> None:
    worker.sync_watchlist_bars()
    assert "Alpaca keys are not set" in caplog.text


def test_sync_job_syncs_watchlist_symbols(client, auth, monkeypatch) -> None:
    client.get("/api/v1/watchlists", headers=auth)  # creates the default watchlist
    fake = FakeMarketData()
    monkeypatch.setattr(worker, "get_market_data", lambda: fake)
    worker.sync_watchlist_bars()
    with SessionLocal() as db:
        assert db.scalar(select(func.count(func.distinct(Bar.symbol)))) == 20
