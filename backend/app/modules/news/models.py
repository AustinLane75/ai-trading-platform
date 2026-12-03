from datetime import datetime

from sqlalchemy import BigInteger, DateTime, Index, String, Text
from sqlalchemy.dialects.postgresql import ARRAY
from sqlalchemy.orm import Mapped, mapped_column

from app.core.db import Base, utcnow


class NewsArticle(Base):
    """A headline from Alpaca's news feed, shared by every user. Kept for reading
    and for the AI briefing; it never feeds the trading rules."""

    __tablename__ = "news_articles"
    __table_args__ = (Index("ix_news_articles_symbols", "symbols", postgresql_using="gin"),)

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=False)
    headline: Mapped[str] = mapped_column(Text)
    summary: Mapped[str] = mapped_column(Text, default="")
    source: Mapped[str] = mapped_column(String(64), default="")
    url: Mapped[str] = mapped_column(Text, default="")
    symbols: Mapped[list[str]] = mapped_column(ARRAY(String(16)), default=list)
    published_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)
    fetched_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
