import uuid

from sqlalchemy import String, Uuid
from sqlalchemy.orm import Mapped, mapped_column

from app.core.db import Base, TimestampMixin


class WaitlistSignup(TimestampMixin, Base):
    """Someone who asked to hear when the product opens. Email only, nothing else
    about them; stored lowercased so the same person can't sign up twice."""

    __tablename__ = "waitlist_signups"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    email: Mapped[str] = mapped_column(String(320), unique=True)
    # What they're most interested in, from a short list on the form (optional).
    interest: Mapped[str | None] = mapped_column(String(32))
