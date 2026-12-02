"""Create, edit and change the status of strategies. Every query is scoped by user_id."""

import uuid

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.modules.audit.service import record
from app.modules.strategies.models import Strategy, StrategyVersion
from app.modules.strategies.schemas import StrategyConfig, StrategyOut, StrategyStatus

# Allowed status changes. "retired" is final.
TRANSITIONS: dict[str, set[str]] = {
    "draft": {"active", "retired"},
    "active": {"paused", "retired"},
    "paused": {"active", "retired"},
    "retired": set(),
}


class NotFoundError(Exception):
    pass


class InvalidTransitionError(Exception):
    pass


def to_out(strategy: Strategy) -> StrategyOut:
    version = strategy.current_version
    assert version is not None  # noqa: S101 - every strategy is created with a version
    return StrategyOut(
        id=strategy.id,
        name=strategy.name,
        status=strategy.status,  # type: ignore[arg-type]
        version=version.version,
        config=StrategyConfig.model_validate(version.config),
        created_at=strategy.created_at,
        updated_at=strategy.updated_at,
    )


def config_of(strategy: Strategy) -> StrategyConfig:
    assert strategy.current_version is not None  # noqa: S101
    return StrategyConfig.model_validate(strategy.current_version.config)


def list_for_user(db: Session, user_id: uuid.UUID) -> list[Strategy]:
    return list(
        db.scalars(
            select(Strategy)
            .where(Strategy.user_id == user_id, Strategy.status != "retired")
            .order_by(Strategy.created_at)
        )
    )


def get_for_user(db: Session, user_id: uuid.UUID, strategy_id: uuid.UUID) -> Strategy:
    strategy = db.scalar(
        select(Strategy).where(Strategy.id == strategy_id, Strategy.user_id == user_id)
    )
    if strategy is None:
        raise NotFoundError
    return strategy


def _add_version(db: Session, strategy: Strategy, config: StrategyConfig, source: str) -> None:
    latest = db.scalar(
        select(func.max(StrategyVersion.version)).where(StrategyVersion.strategy_id == strategy.id)
    )
    version = StrategyVersion(
        strategy_id=strategy.id,
        version=(latest or 0) + 1,
        config=config.model_dump(mode="json"),
        source=source,
    )
    db.add(version)
    db.flush()
    strategy.current_version_id = version.id
    strategy.current_version = version


def create(
    db: Session, user_id: uuid.UUID, name: str, config: StrategyConfig, source: str = "template"
) -> Strategy:
    strategy = Strategy(user_id=user_id, name=name, status="draft")
    db.add(strategy)
    db.flush()
    _add_version(db, strategy, config, source)
    record(db, user_id, "strategy.created", {"strategy_id": str(strategy.id), "name": name})
    db.commit()
    return strategy


def update(
    db: Session,
    user_id: uuid.UUID,
    strategy_id: uuid.UUID,
    name: str | None,
    config: StrategyConfig | None,
) -> Strategy:
    strategy = get_for_user(db, user_id, strategy_id)
    if strategy.status == "retired":
        raise InvalidTransitionError("Retired strategies can't be edited")
    if name is not None:
        strategy.name = name
    if config is not None and config.model_dump(mode="json") != config_of(strategy).model_dump(
        mode="json"
    ):
        _add_version(db, strategy, config, "manual")
    record(db, user_id, "strategy.updated", {"strategy_id": str(strategy.id)})
    db.commit()
    return strategy


def set_status(
    db: Session, user_id: uuid.UUID, strategy_id: uuid.UUID, status: StrategyStatus
) -> Strategy:
    strategy = get_for_user(db, user_id, strategy_id)
    if status not in TRANSITIONS[strategy.status]:
        raise InvalidTransitionError(f"Can't go from {strategy.status} to {status}")
    record(
        db,
        user_id,
        "strategy.status",
        {"strategy_id": str(strategy.id), "from": strategy.status, "to": status},
    )
    strategy.status = status
    db.commit()
    return strategy


def active_strategies(db: Session) -> list[Strategy]:
    """Every active strategy for every user: what the worker evaluates."""
    return list(db.scalars(select(Strategy).where(Strategy.status == "active")))
