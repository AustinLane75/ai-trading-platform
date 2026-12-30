import uuid
from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, String, Text, Uuid
from sqlalchemy.orm import Mapped, mapped_column

from app.core.db import Base, TimestampMixin


class BrokerConnection(TimestampMixin, Base):
    """A user's own Alpaca paper account. Both keys are stored encrypted
    (app.core.crypto) and never sent back to the browser."""

    __tablename__ = "broker_connections"

    user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("users.id", ondelete="CASCADE"), primary_key=True
    )
    api_key_enc: Mapped[str] = mapped_column(Text)
    secret_key_enc: Mapped[str] = mapped_column(Text)
    # Shown in Settings so people can tell which Alpaca account is connected.
    account_number: Mapped[str] = mapped_column(String(32))
    key_hint: Mapped[str] = mapped_column(String(8))
    verified_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
