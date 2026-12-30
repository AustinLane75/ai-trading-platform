import uuid
from datetime import UTC, datetime

from apscheduler.triggers.cron import CronTrigger
from sqlalchemy import func, select

from app import worker
from app.core.db import SessionLocal
from app.modules.auth.models import User
from app.modules.market_data.fake import FakeMarketData
from app.modules.market_data.models import Bar


def jobs() -> dict:
    return {job.id: job for job in worker.build_scheduler().get_jobs()}


def test_sync_job_runs_after_the_close_on_weekdays() -> None:
    trigger = jobs()["after_close"].trigger
    assert isinstance(trigger, CronTrigger)
    friday_evening = datetime(2026, 12, 4, 22, 0, tzinfo=UTC)  # 5 PM New York
    next_run = trigger.get_next_fire_time(None, friday_evening)
    assert next_run.strftime("%a %H:%M") == "Mon 16:30"


def test_sync_job_skips_without_keys(caplog) -> None:
    worker.sync_watchlist_bars()
    assert "no one has connected Alpaca" in caplog.text


def test_sync_job_syncs_watchlist_symbols(client, auth, monkeypatch) -> None:
    client.get("/api/v1/watchlists", headers=auth)  # creates the default watchlist
    fake = FakeMarketData()
    monkeypatch.setattr(worker, "market_data_for", lambda db, uid: fake)
    monkeypatch.setattr(worker, "connected_user_ids", lambda db: list(db.scalars(select(User.id))))
    worker.sync_watchlist_bars()
    with SessionLocal() as db:
        assert db.scalar(select(func.count(func.distinct(Bar.symbol)))) == 20


def test_trade_job_runs_every_five_minutes_in_market_hours() -> None:
    trigger = jobs()["trade"].trigger
    friday_close = datetime(2026, 12, 4, 21, 1, tzinfo=UTC)  # 4:01 PM New York
    first = trigger.get_next_fire_time(None, friday_close)
    assert first.strftime("%a %H:%M") == "Mon 09:00"
    second = trigger.get_next_fire_time(first, first)
    assert (second - first).seconds == 300


def test_trade_job_skips_without_keys(caplog) -> None:
    worker.trade()
    assert "Skipping trade run" in caplog.text


def test_trade_job_does_nothing_when_market_closed(monkeypatch) -> None:
    from app.modules.broker.fake import FakeBroker

    fake = FakeBroker()
    monkeypatch.setattr(worker, "broker_for", lambda db, uid: fake)
    monkeypatch.setattr(worker, "connected_user_ids", lambda db: [uuid.uuid4()])
    worker.trade()
    assert fake.placed == {}
