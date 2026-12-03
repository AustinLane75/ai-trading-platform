import uuid

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.modules.ai.fake import FakeAI
from app.modules.ai.models import AIRequest
from app.modules.ai.schemas import AIExplanation, AIStrategyProposal, AIStrategySettings
from app.modules.ai.service import BUILDER_INSTRUCTIONS
from app.modules.auth.models import User
from app.modules.execution.models import Decision
from app.modules.strategies import service as strategies
from app.modules.strategies.schemas import TrendPullbackConfig

URL = "/api/v1/ai"
PROMPT = "Conservative dip buying in big tech, small losses, sell within two weeks."


def proposal(**settings) -> AIStrategyProposal:
    base = TrendPullbackConfig().model_dump(exclude={"template"})
    return AIStrategyProposal(
        name="Careful tech dips",
        summary="Buys short pullbacks in uptrends and exits within two weeks.",
        reasoning=["Shorter holding period to match 'within two weeks'."],
        unsupported=[],
        settings=AIStrategySettings(**{**base, **settings}),
    )


def test_draft_is_validated_and_not_saved(client: TestClient, auth: dict, ai: FakeAI) -> None:
    ai.answers[AIStrategyProposal] = lambda _: proposal(max_holding_days=10, risk_per_trade_pct=0.5)
    response = client.post(f"{URL}/strategy-draft", json={"prompt": PROMPT}, headers=auth)
    assert response.status_code == 200, response.text
    draft = response.json()
    assert draft["config"]["max_holding_days"] == 10
    assert draft["config"]["template"] == "trend_pullback"
    assert PROMPT in ai.prompts[0][1]
    assert client.get("/api/v1/strategies", headers=auth).json() == []  # nothing saved

    saved = client.post(
        "/api/v1/strategies",
        json={"name": draft["name"], "config": draft["config"], "source": "ai"},
        headers=auth,
    )
    assert saved.status_code == 201
    assert saved.json()["status"] == "draft"  # still needs a human to activate


def test_out_of_range_settings_are_retried_with_the_errors(
    client: TestClient, auth: dict, ai: FakeAI
) -> None:
    answers = iter([proposal(risk_per_trade_pct=5), proposal(risk_per_trade_pct=1.5)])
    ai.answers[AIStrategyProposal] = lambda _: next(answers)
    draft = client.post(f"{URL}/strategy-draft", json={"prompt": PROMPT}, headers=auth).json()
    assert draft["config"]["risk_per_trade_pct"] == 1.5
    assert "rejected" in ai.prompts[1][1]


def test_gives_up_after_two_bad_answers(client: TestClient, auth: dict, ai: FakeAI) -> None:
    ai.answers[AIStrategyProposal] = lambda _: proposal(sma_fast=300, sma_slow=100)
    response = client.post(f"{URL}/strategy-draft", json={"prompt": PROMPT}, headers=auth)
    assert response.status_code == 502
    assert "allowed ranges" in response.json()["detail"]


def test_unsupported_requests_are_passed_through(
    client: TestClient, auth: dict, ai: FakeAI
) -> None:
    def answer(_: str) -> AIStrategyProposal:
        p = proposal()
        p.unsupported = ["Short selling", "3x leverage"]
        return p

    ai.answers[AIStrategyProposal] = answer
    draft = client.post(
        f"{URL}/strategy-draft", json={"prompt": "Short tech stocks with 3x leverage"}, headers=auth
    ).json()
    assert draft["unsupported"] == ["Short selling", "3x leverage"]


def test_instructions_carry_the_real_limits() -> None:
    assert "risk_per_trade_pct (number, default 1.0, > 0 and <= 2.0)" in BUILDER_INSTRUCTIONS
    assert "unsupported" in BUILDER_INSTRUCTIONS


def test_daily_limit_and_usage_log(
    client: TestClient, auth: dict, ai: FakeAI, db: Session, monkeypatch
) -> None:
    monkeypatch.setattr(get_settings(), "ai_daily_request_limit", 2)
    ai.answers[AIStrategyProposal] = lambda _: proposal()
    for _ in range(2):
        assert client.post(
            f"{URL}/strategy-draft", json={"prompt": PROMPT}, headers=auth
        ).is_success
    blocked = client.post(f"{URL}/strategy-draft", json={"prompt": PROMPT}, headers=auth)
    assert blocked.status_code == 429
    assert len(ai.prompts) == 2  # the blocked one never reached the model
    status = client.get(f"{URL}/status", headers=auth).json()
    assert status["used_today"] == 2 and status["daily_limit"] == 2
    assert db.scalar(select(func.sum(AIRequest.input_tokens))) == 2400


def test_failures_are_logged_and_explained(client: TestClient, auth: dict, ai: FakeAI, db) -> None:
    ai.fail = True
    response = client.post(f"{URL}/strategy-draft", json={"prompt": PROMPT}, headers=auth)
    assert response.status_code == 502
    assert "spend limit" in response.json()["detail"]
    assert db.scalar(select(AIRequest.status)) == "error"


def test_not_configured(unconfigured_client: TestClient) -> None:
    creds = {"email": "n@example.com", "password": "a-long-enough-password"}
    unconfigured_client.post("/api/v1/auth/register", json=creds)
    token = unconfigured_client.post("/api/v1/auth/login", json=creds).json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}
    response = unconfigured_client.post(
        f"{URL}/strategy-draft", json={"prompt": PROMPT}, headers=headers
    )
    assert response.status_code == 503
    assert response.json()["code"] == "ai_not_configured"
    assert unconfigured_client.get(f"{URL}/status", headers=headers).json()["configured"] is False


@pytest.fixture
def decision_id(db: Session, auth: dict) -> uuid.UUID:
    user_id = db.scalar(select(User.id))
    s = strategies.create(db, user_id, "Pullback", TrendPullbackConfig())
    d = Decision(
        user_id=user_id,
        strategy_id=s.id,
        strategy_version_id=s.current_version_id,
        symbol="NVDA",
        action="buy",
        as_of=__import__("datetime").date(2026, 11, 26),
        price=171.32,
        reasons=["RSI 37.8 is below 40 (a pullback)"],
        indicators={"rsi": 37.8},
        status="rejected",
        qty=58,
        risk_reasons=["Daily loss 3.12% reached the 3% limit"],
    )
    db.add(d)
    db.commit()
    return d.id


def test_explanation_is_cached(client: TestClient, auth: dict, ai: FakeAI, decision_id) -> None:
    ai.answers[AIExplanation] = lambda _: AIExplanation(
        summary="The account was down more than 3% today, so new buys were paused.",
        points=["The daily loss limit protects against bad days compounding."],
    )
    first = client.post(f"{URL}/explain/decisions/{decision_id}", headers=auth)
    assert first.status_code == 200
    assert "3%" in first.json()["summary"]
    assert "Daily loss 3.12%" in ai.prompts[0][1]  # the real facts were sent
    again = client.post(f"{URL}/explain/decisions/{decision_id}", headers=auth)
    assert again.json() == first.json()
    assert len(ai.prompts) == 1  # paid for once


def test_cannot_explain_someone_elses_decision(
    client: TestClient, auth: dict, ai: FakeAI, decision_id
) -> None:
    creds = {"email": "other@example.com", "password": "another-long-password"}
    client.post("/api/v1/auth/register", json=creds)
    token = client.post("/api/v1/auth/login", json=creds).json()["access_token"]
    response = client.post(
        f"{URL}/explain/decisions/{decision_id}", headers={"Authorization": f"Bearer {token}"}
    )
    assert response.status_code == 404
    assert ai.prompts == []


def test_builder_instructions_cover_new_settings_and_watchlist() -> None:
    from app.modules.ai.service import BUILDER_INSTRUCTIONS

    assert "min_down_days" in BUILDER_INSTRUCTIONS
    assert "watchlist" in BUILDER_INSTRUCTIONS
