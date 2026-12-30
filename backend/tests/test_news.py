from datetime import UTC, datetime, timedelta

from fastapi.testclient import TestClient
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app import worker
from app.core.db import SessionLocal
from app.modules.ai.fake import FakeAI
from app.modules.ai.schemas import AIBriefing, AINewsNote
from app.modules.broker.fake import FakeBroker
from app.modules.news import service
from app.modules.news.fake import FakeNews
from app.modules.news.models import NewsArticle

NOW = datetime.now(UTC)


def test_sync_stores_headlines_once(db: Session) -> None:
    feed = FakeNews(now=NOW)
    first = service.sync_news(db, feed, ["AAPL", "SPY"])
    assert (first.fetched, first.new) == (4, 4)
    again = service.sync_news(db, feed, ["SPY", "AAPL"])
    assert (again.fetched, again.new) == (4, 0)
    assert db.scalar(select(func.count()).select_from(NewsArticle)) == 4


def test_sync_batches_long_symbol_lists(db: Session) -> None:
    feed = FakeNews(now=NOW)
    symbols = [f"S{i:02d}" for i in range(45)]
    service.sync_news(db, feed, symbols)
    assert [len(c) for c in feed.calls] == [20, 20, 5]


def test_recent_news_filters_by_symbol_and_time(db: Session) -> None:
    service.sync_news(db, FakeNews(now=NOW), ["AAPL", "SPY"])
    aapl = service.recent_news(db, ["AAPL"])
    assert [n.symbols for n in aapl] == [["AAPL"], ["AAPL"]]
    assert aapl[0].published_at > aapl[1].published_at
    recent = service.recent_news(db, ["AAPL", "SPY"], since=NOW - timedelta(minutes=90))
    assert len(recent) == 1
    assert service.recent_news(db, []) == []


def test_news_api_lists_watchlist_and_holdings(client: TestClient, auth: dict) -> None:
    refreshed = client.post("/api/v1/news/refresh", headers=auth)
    assert refreshed.status_code == 200
    # 20 default watchlist symbols; SPY (held) is already on it.
    assert refreshed.json()["symbols"] == 20
    everything = client.get("/api/v1/news", headers=auth).json()
    assert len(everything) == 40
    one = client.get("/api/v1/news", params={"symbol": "msft"}, headers=auth).json()
    assert {n["symbols"][0] for n in one} == {"MSFT"}


def test_news_requires_login(client: TestClient) -> None:
    assert client.get("/api/v1/news").status_code == 401


def test_refresh_without_alpaca_keys(unconfigured_client: TestClient) -> None:
    creds = {"email": "n@example.com", "password": "a-long-enough-password"}
    unconfigured_client.post("/api/v1/auth/register", json=creds)
    token = unconfigured_client.post("/api/v1/auth/login", json=creds).json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}
    response = unconfigured_client.post("/api/v1/news/refresh", headers=headers)
    assert response.status_code == 503
    assert response.json()["code"] == "broker_not_configured"


def _briefing(prompt: str) -> AIBriefing:
    import json

    facts = json.loads(prompt)
    ids = [h["id"] for h in facts["headlines"] if "SPY" in h["symbols"]]
    return AIBriefing(
        headline="A quiet day; the account rose about 0.5%.",
        account=["Equity is $101,250.", "One holding: SPY.", "Cash is $91,000.", "extra"],
        activity=["No strategy decisions today."],
        news=[
            AINewsNote(symbol="spy", note="Two SPY stories.", article_ids=ids + ids + [999999]),
            AINewsNote(symbol="XYZ", note="Made up.", article_ids=[424242]),
        ],
    )


def test_briefing_uses_facts_and_only_real_articles(
    client: TestClient, auth: dict, ai: FakeAI
) -> None:
    ai.answers[AIBriefing] = _briefing
    assert client.get("/api/v1/ai/briefings/latest", headers=auth).json() is None

    response = client.post("/api/v1/ai/briefings", headers=auth)
    assert response.status_code == 200
    body = response.json()
    assert body["headline"].startswith("A quiet day")
    assert len(body["account"]) == 3  # trimmed
    # The made-up note is dropped; repeated and unknown ids are ignored.
    assert [n["symbol"] for n in body["news"]] == ["SPY"]
    assert len(body["news"][0]["articles"]) == 2
    assert body["news"][0]["articles"][0]["url"].startswith("https://")

    instructions, prompt = ai.prompts[-1]
    assert "Never give advice" in instructions
    assert '"equity": 101250.0' in prompt
    assert '"gain_pct": 5.13' in prompt  # fractions are sent as percents
    assert '"trading_switched_on": true' in prompt

    latest = client.get("/api/v1/ai/briefings/latest", headers=auth).json()
    assert latest["headline"] == body["headline"]
    status = client.get("/api/v1/ai/status", headers=auth).json()
    assert status["used_today"] == 1


def test_briefing_again_today_replaces_it(client: TestClient, auth: dict, ai: FakeAI) -> None:
    ai.answers[AIBriefing] = _briefing
    client.post("/api/v1/ai/briefings", headers=auth)
    client.post("/api/v1/ai/briefings", headers=auth)
    from app.modules.ai.models import Briefing

    with SessionLocal() as db:
        assert db.scalar(select(func.count()).select_from(Briefing)) == 1


def test_briefing_survives_broker_and_news_outages(
    client: TestClient, auth: dict, ai: FakeAI, broker: FakeBroker, news: FakeNews
) -> None:
    ai.answers[AIBriefing] = _briefing
    broker.fail = True
    news.fail = True
    response = client.post("/api/v1/ai/briefings", headers=auth)
    assert response.status_code == 200
    assert response.json()["news"] == []
    assert "Account could not be loaded" in ai.prompts[-1][1]


def test_briefing_respects_daily_limit(
    client: TestClient, auth: dict, ai: FakeAI, monkeypatch
) -> None:
    from app.core.config import get_settings

    ai.answers[AIBriefing] = _briefing
    monkeypatch.setattr(get_settings(), "ai_daily_request_limit", 0)
    assert client.post("/api/v1/ai/briefings", headers=auth).status_code == 429


def test_news_job_runs_every_half_hour_on_weekdays() -> None:
    trigger = {j.id: j for j in worker.build_scheduler().get_jobs()}["news"].trigger
    saturday = datetime(2026, 12, 5, 15, 0, tzinfo=UTC)
    first = trigger.get_next_fire_time(None, saturday)
    assert first.strftime("%a %H:%M") == "Mon 07:00"


def test_worker_writes_briefings_for_each_user(
    client: TestClient, auth: dict, ai: FakeAI, monkeypatch
) -> None:
    from app.core.config import get_settings
    from app.modules.ai.models import Briefing

    ai.answers[AIBriefing] = _briefing
    monkeypatch.setattr(type(get_settings()), "openai_configured", property(lambda _: True))
    monkeypatch.setattr(worker, "get_ai_client", lambda: ai)
    monkeypatch.setattr(worker, "broker_for", lambda db, uid: FakeBroker())
    worker.write_briefings()
    with SessionLocal() as db:
        assert db.scalar(select(func.count()).select_from(Briefing)) == 1


def test_worker_skips_briefings_without_openai(caplog) -> None:
    caplog.set_level("INFO")
    worker.write_briefings()
    assert "OPENAI_API_KEY is not set" in caplog.text
