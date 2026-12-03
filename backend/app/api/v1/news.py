"""Headlines for the user's symbols. Read-only; news never drives a trade."""

import uuid
from typing import Annotated

from fastapi import APIRouter, Query
from sqlalchemy.orm import Session

from app.api.deps import CurrentUser, DbSession, NewsFeed, OptionalBroker
from app.modules.broker.client import BrokerClient, BrokerError
from app.modules.news import service
from app.modules.news.schemas import NewsArticleOut, NewsSyncResult
from app.modules.watchlists.service import user_symbols

router = APIRouter(tags=["news"])


def _symbols(db: Session, user_id: uuid.UUID, broker: BrokerClient | None) -> list[str]:
    symbols = set(user_symbols(db, user_id))
    if broker is not None:
        try:
            symbols |= {p.symbol for p in broker.list_positions()}
        except BrokerError:
            pass
    return sorted(symbols)


@router.get("/news", response_model=list[NewsArticleOut])
def list_news(
    user: CurrentUser,
    db: DbSession,
    broker: OptionalBroker,
    symbol: Annotated[str | None, Query(max_length=16)] = None,
    limit: Annotated[int, Query(ge=1, le=100)] = 40,
) -> list[NewsArticleOut]:
    """Cached headlines, newest first: one symbol, or all of your watchlist and holdings."""
    symbols = [symbol.upper()] if symbol else _symbols(db, user.id, broker)
    return service.recent_news(db, symbols, limit=limit)


@router.post("/news/refresh", response_model=NewsSyncResult)
def refresh_news(
    user: CurrentUser, db: DbSession, broker: OptionalBroker, feed: NewsFeed
) -> NewsSyncResult:
    """Fetch the latest headlines from Alpaca now (the worker also does this every 30 minutes)."""
    return service.sync_news(db, feed, _symbols(db, user.id, broker))
