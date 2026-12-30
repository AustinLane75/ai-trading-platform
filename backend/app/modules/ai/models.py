import uuid
from datetime import date

from sqlalchemy import Date, ForeignKey, Integer, String, UniqueConstraint, Uuid
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.core.db import Base, TimestampMixin


class AIRequest(TimestampMixin, Base):
    """One call to the model: who, what for, and how many tokens. Used for the
    daily limit and so you can see what AI use is costing."""

    __tablename__ = "ai_requests"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), index=True
    )
    kind: Mapped[str] = mapped_column(
        String(32)
    )  # strategy_draft | explain_decision | briefing | coach
    model: Mapped[str] = mapped_column(String(64))
    status: Mapped[str] = mapped_column(String(16))  # ok | error
    input_tokens: Mapped[int] = mapped_column(Integer, default=0)
    output_tokens: Mapped[int] = mapped_column(Integer, default=0)


class Briefing(TimestampMixin, Base):
    """The AI's daily summary for one user and one New York trading day. Writing
    it again the same day replaces it."""

    __tablename__ = "briefings"
    __table_args__ = (UniqueConstraint("user_id", "day"),)

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), index=True
    )
    day: Mapped[date] = mapped_column(Date)
    content: Mapped[dict] = mapped_column(JSONB)
    model: Mapped[str] = mapped_column(String(64))


class CoachReview(TimestampMixin, Base):
    """The weekly coach's review for one user, covering the seven days up to and
    including `period_end`. Writing it again for the same end date replaces it."""

    __tablename__ = "coach_reviews"
    __table_args__ = (UniqueConstraint("user_id", "period_end"),)

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), index=True
    )
    period_end: Mapped[date] = mapped_column(Date)
    content: Mapped[dict] = mapped_column(JSONB)
    model: Mapped[str] = mapped_column(String(64))
