import uuid
from datetime import datetime

from sqlalchemy import Boolean, DateTime, ForeignKey, Integer, Numeric, Uuid
from sqlalchemy.orm import Mapped, mapped_column

from app.core.db import Base, utcnow


class RiskSettings(Base):
    """Account-level hard limits. Only the user can change them; the AI never can."""

    __tablename__ = "risk_settings"

    user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("users.id", ondelete="CASCADE"), primary_key=True
    )
    max_position_pct: Mapped[float] = mapped_column(Numeric(6, 2), default=10)
    max_exposure_pct: Mapped[float] = mapped_column(Numeric(6, 2), default=100)
    max_daily_loss_pct: Mapped[float] = mapped_column(Numeric(6, 2), default=3)
    max_open_positions: Mapped[int] = mapped_column(Integer, default=10)
    # The kill switch: False stops all new orders.
    trading_enabled: Mapped[bool] = mapped_column(Boolean, default=True)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, onupdate=utcnow
    )
