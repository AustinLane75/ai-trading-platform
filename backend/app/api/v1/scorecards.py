"""Report cards, "is it still working?" checks and the readiness guide. Read-only."""

import uuid

from fastapi import APIRouter, HTTPException, status

from app.api.deps import CurrentUser, DbSession
from app.modules.scorecard import service
from app.modules.scorecard.schemas import Scorecard
from app.modules.strategies import service as strategies

router = APIRouter(tags=["scorecards"])


@router.get("/scorecards", response_model=list[Scorecard])
def list_scorecards(user: CurrentUser, db: DbSession) -> list[Scorecard]:
    """One scorecard per strategy that isn't retired."""
    return service.scorecards(db, user.id)


@router.get("/scorecards/{strategy_id}", response_model=Scorecard)
def get_scorecard(strategy_id: uuid.UUID, user: CurrentUser, db: DbSession) -> Scorecard:
    try:
        strategy = strategies.get_for_user(db, user.id, strategy_id)
    except strategies.NotFoundError:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Strategy not found") from None
    return service.scorecard(db, strategy)
