import uuid
from datetime import date, datetime

from sqlalchemy import (
    Date,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    Numeric,
    String,
    UniqueConstraint,
    Uuid,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.core.db import Base, TimestampMixin, utcnow

ACTIVE_POSITION = ("opening", "open", "closing")


class Decision(TimestampMixin, Base):
    """One signal from one strategy on one bar, and what happened to it.

    status: pending -> submitted | rejected | skipped | expired
    """

    __tablename__ = "decisions"
    __table_args__ = (UniqueConstraint("strategy_id", "symbol", "action", "as_of"),)

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), index=True
    )
    strategy_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("strategies.id", ondelete="CASCADE"), index=True
    )
    strategy_version_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("strategy_versions.id"))
    symbol: Mapped[str] = mapped_column(String(16))
    action: Mapped[str] = mapped_column(String(8))  # buy | sell
    as_of: Mapped[date] = mapped_column(Date)  # the bar the signal came from
    price: Mapped[float] = mapped_column(Numeric(14, 4))  # close of that bar
    reasons: Mapped[list] = mapped_column(JSONB, default=list)
    indicators: Mapped[dict] = mapped_column(JSONB, default=dict)
    status: Mapped[str] = mapped_column(String(16), default="pending")
    qty: Mapped[int | None] = mapped_column(Integer)
    risk_reasons: Mapped[list] = mapped_column(JSONB, default=list)
    position_id: Mapped[uuid.UUID | None] = mapped_column(Uuid)
    # Plain-English explanation from the AI, saved so it's only paid for once.
    explanation: Mapped[dict | None] = mapped_column(JSONB)
    executed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class StrategyPosition(TimestampMixin, Base):
    """Shares a strategy holds in one symbol, with its stop-loss.

    status: opening -> open -> closing -> closed, or opening -> cancelled
    """

    __tablename__ = "strategy_positions"
    __table_args__ = (
        # At most one live position per strategy and symbol, enforced by the database.
        Index(
            "uq_strategy_positions_active",
            "strategy_id",
            "symbol",
            unique=True,
            postgresql_where=text("status IN ('opening', 'open', 'closing')"),
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), index=True
    )
    strategy_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("strategies.id", ondelete="CASCADE"), index=True
    )
    symbol: Mapped[str] = mapped_column(String(16))
    qty: Mapped[int] = mapped_column(Integer)
    status: Mapped[str] = mapped_column(String(16), default="opening")
    atr_at_entry: Mapped[float] = mapped_column(Numeric(14, 4))
    entry_price: Mapped[float | None] = mapped_column(Numeric(14, 4))
    entry_date: Mapped[date | None] = mapped_column(Date)
    stop_price: Mapped[float | None] = mapped_column(Numeric(14, 4))
    exit_price: Mapped[float | None] = mapped_column(Numeric(14, 4))
    exit_reason: Mapped[str | None] = mapped_column(String(200))
    closed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, onupdate=utcnow
    )


class TradeOrder(TimestampMixin, Base):
    """Every order this app sent to Alpaca. client_order_id makes retries safe:
    Alpaca refuses a second order with the same id, and we look it up first."""

    __tablename__ = "trade_orders"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), index=True
    )
    position_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("strategy_positions.id", ondelete="CASCADE"), index=True
    )
    client_order_id: Mapped[str] = mapped_column(String(128), unique=True)
    broker_order_id: Mapped[str | None] = mapped_column(String(64))
    purpose: Mapped[str] = mapped_column(String(8))  # entry | exit | stop
    symbol: Mapped[str] = mapped_column(String(16))
    side: Mapped[str] = mapped_column(String(4))
    qty: Mapped[int] = mapped_column(Integer)
    stop_price: Mapped[float | None] = mapped_column(Numeric(14, 4))
    status: Mapped[str] = mapped_column(String(24), default="new")
    filled_qty: Mapped[int] = mapped_column(Integer, default=0)
    filled_avg_price: Mapped[float | None] = mapped_column(Numeric(14, 4))
    filled_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, onupdate=utcnow
    )
