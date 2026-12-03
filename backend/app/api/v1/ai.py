"""AI endpoints. They only propose and explain; nothing here saves a strategy,
changes a setting or places an order."""

import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status

from app.api.deps import CurrentUser, DbSession
from app.modules.ai import service
from app.modules.ai.client import AIClient, get_ai_client
from app.modules.ai.schemas import AIStatus, DraftRequest, Explanation, StrategyDraft

router = APIRouter(tags=["ai"])

AI = Annotated[AIClient, Depends(get_ai_client)]

LIMIT = HTTPException(
    status.HTTP_429_TOO_MANY_REQUESTS,
    "Daily AI request limit reached. It resets at midnight New York time; "
    "raise AI_DAILY_REQUEST_LIMIT in .env if you need more.",
)


@router.get("/ai/status", response_model=AIStatus)
def ai_status(user: CurrentUser, db: DbSession) -> AIStatus:
    return service.status(db, user.id)


@router.post("/ai/strategy-draft", response_model=StrategyDraft)
def draft_strategy(body: DraftRequest, user: CurrentUser, db: DbSession, ai: AI) -> StrategyDraft:
    """Turn a plain-English description into validated settings. Saves nothing."""
    try:
        return service.draft_strategy(db, ai, user.id, body.prompt)
    except service.DailyLimitError:
        raise LIMIT from None


@router.post("/ai/explain/decisions/{decision_id}", response_model=Explanation)
def explain_decision(
    decision_id: uuid.UUID, user: CurrentUser, db: DbSession, ai: AI
) -> Explanation:
    try:
        return service.explain_decision(db, ai, user.id, decision_id)
    except service.NotFoundError:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Decision not found") from None
    except service.DailyLimitError:
        raise LIMIT from None
