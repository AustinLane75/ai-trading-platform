"""Strategies, their decision log, and dry-run previews.

There is no endpoint here (or anywhere in the API) that places an order. Orders
come only from the worker, after the risk engine approves them.
"""

import uuid
from typing import Literal

from fastapi import APIRouter, HTTPException, Query, status
from sqlalchemy import select

from app.api.deps import CurrentUser, DbSession
from app.modules.execution import service as execution
from app.modules.execution.models import ACTIVE_POSITION, Decision, StrategyPosition
from app.modules.execution.schemas import DecisionOut, PreviewResult, StrategyPositionOut
from app.modules.strategies import service
from app.modules.strategies.models import Strategy
from app.modules.strategies.schemas import (
    StrategyConfig,
    StrategyCreate,
    StrategyOut,
    StrategyUpdate,
)

router = APIRouter(tags=["strategies"])

Action = Literal["activate", "pause", "retire"]
TARGET = {"activate": "active", "pause": "paused", "retire": "retired"}


def _get(db: DbSession, user: CurrentUser, strategy_id: uuid.UUID) -> Strategy:
    try:
        return service.get_for_user(db, user.id, strategy_id)
    except service.NotFoundError:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Strategy not found") from None


@router.get("/strategies", response_model=list[StrategyOut])
def list_strategies(user: CurrentUser, db: DbSession) -> list[StrategyOut]:
    return [service.to_out(s) for s in service.list_for_user(db, user.id)]


@router.post("/strategies", response_model=StrategyOut, status_code=status.HTTP_201_CREATED)
def create_strategy(body: StrategyCreate, user: CurrentUser, db: DbSession) -> StrategyOut:
    return service.to_out(service.create(db, user.id, body.name, body.config, body.source))


@router.get("/strategies/{strategy_id}", response_model=StrategyOut)
def get_strategy(strategy_id: uuid.UUID, user: CurrentUser, db: DbSession) -> StrategyOut:
    return service.to_out(_get(db, user, strategy_id))


@router.patch("/strategies/{strategy_id}", response_model=StrategyOut)
def update_strategy(
    strategy_id: uuid.UUID, body: StrategyUpdate, user: CurrentUser, db: DbSession
) -> StrategyOut:
    _get(db, user, strategy_id)
    try:
        strategy = service.update(db, user.id, strategy_id, body.name, body.config)
    except service.InvalidTransitionError as exc:
        raise HTTPException(status.HTTP_409_CONFLICT, str(exc)) from None
    return service.to_out(strategy)


@router.post("/strategies/{strategy_id}/{action}", response_model=StrategyOut)
def change_status(
    strategy_id: uuid.UUID, action: Action, user: CurrentUser, db: DbSession
) -> StrategyOut:
    _get(db, user, strategy_id)
    if action == "retire":
        holding = db.scalar(
            select(StrategyPosition.id).where(
                StrategyPosition.strategy_id == strategy_id,
                StrategyPosition.status.in_(ACTIVE_POSITION),
            )
        )
        if holding:
            raise HTTPException(
                status.HTTP_409_CONFLICT,
                "This strategy still holds positions. Pause it and let them close first.",
            )
    try:
        strategy = service.set_status(db, user.id, strategy_id, TARGET[action])  # type: ignore[arg-type]
    except service.InvalidTransitionError as exc:
        raise HTTPException(status.HTTP_409_CONFLICT, str(exc)) from None
    return service.to_out(strategy)


@router.post("/strategies/preview", response_model=PreviewResult)
def preview(config: StrategyConfig, user: CurrentUser, db: DbSession) -> PreviewResult:
    """What these rules would buy on the latest bars of your watchlist. Places nothing."""
    return execution.preview(db, user.id, config)


@router.get("/decisions", response_model=list[DecisionOut])
def list_decisions(
    user: CurrentUser,
    db: DbSession,
    strategy_id: uuid.UUID | None = None,
    limit: int = Query(100, ge=1, le=500),
) -> list[DecisionOut]:
    query = (
        select(Decision, Strategy.name)
        .join(Strategy, Strategy.id == Decision.strategy_id)
        .where(Decision.user_id == user.id)
    )
    if strategy_id is not None:
        query = query.where(Decision.strategy_id == strategy_id)
    rows = db.execute(query.order_by(Decision.created_at.desc()).limit(limit)).all()
    return [
        DecisionOut(
            id=d.id,
            strategy_id=d.strategy_id,
            strategy_name=name,
            symbol=d.symbol,
            action=d.action,
            as_of=d.as_of,
            price=float(d.price),
            reasons=d.reasons,
            status=d.status,
            qty=d.qty,
            risk_reasons=d.risk_reasons,
            created_at=d.created_at,
            executed_at=d.executed_at,
        )
        for d, name in rows
    ]


@router.get("/strategy-positions", response_model=list[StrategyPositionOut])
def list_positions(
    user: CurrentUser, db: DbSession, strategy_id: uuid.UUID | None = None
) -> list[StrategyPositionOut]:
    query = select(StrategyPosition).where(
        StrategyPosition.user_id == user.id, StrategyPosition.status != "cancelled"
    )
    if strategy_id is not None:
        query = query.where(StrategyPosition.strategy_id == strategy_id)
    rows = db.scalars(query.order_by(StrategyPosition.created_at.desc()).limit(200))
    return [
        StrategyPositionOut(
            id=p.id,
            strategy_id=p.strategy_id,
            symbol=p.symbol,
            qty=p.qty,
            status=p.status,
            entry_price=_opt(p.entry_price),
            entry_date=p.entry_date,
            stop_price=_opt(p.stop_price),
            exit_price=_opt(p.exit_price),
            exit_reason=p.exit_reason,
            created_at=p.created_at,
            closed_at=p.closed_at,
        )
        for p in rows
    ]


def _opt(value: object) -> float | None:
    return None if value is None else float(value)  # type: ignore[arg-type]
