"""Shared FastAPI dependencies."""

from typing import Annotated

from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.core.db import get_db
from app.core.security import decode_access_token
from app.modules.auth.models import User
from app.modules.broker import connections
from app.modules.broker.client import BrokerClient, BrokerNotConfiguredError
from app.modules.market_data.client import MarketDataClient
from app.modules.news.client import NewsClient

DbSession = Annotated[Session, Depends(get_db)]

_bearer = HTTPBearer(auto_error=False)


def get_current_user(
    db: DbSession,
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(_bearer)],
) -> User:
    unauthorized = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Not authenticated",
        headers={"WWW-Authenticate": "Bearer"},
    )
    if credentials is None:
        raise unauthorized
    user_id = decode_access_token(credentials.credentials)
    if user_id is None:
        raise unauthorized
    user = db.get(User, user_id)
    if user is None:
        raise unauthorized
    return user


CurrentUser = Annotated[User, Depends(get_current_user)]


# Alpaca, through the signed-in user's own account (app.modules.broker.connections).
# Each raises BrokerNotConfiguredError, a 503 asking them to connect, when they haven't.
# Tests replace these functions with fakes.


def get_broker(user: CurrentUser, db: DbSession) -> BrokerClient:
    return connections.broker_for(db, user.id)


def get_market_data(user: CurrentUser, db: DbSession) -> MarketDataClient:
    return connections.market_data_for(db, user.id)


def get_news_client(user: CurrentUser, db: DbSession) -> NewsClient:
    return connections.news_for(db, user.id)


Broker = Annotated[BrokerClient, Depends(get_broker)]
MarketData = Annotated[MarketDataClient, Depends(get_market_data)]
NewsFeed = Annotated[NewsClient, Depends(get_news_client)]


def get_optional_broker(user: CurrentUser, db: DbSession) -> BrokerClient | None:
    """For actions that must work even without Alpaca, like the kill switch."""
    try:
        return connections.broker_for(db, user.id)
    except BrokerNotConfiguredError:
        return None


def get_optional_market_data(user: CurrentUser, db: DbSession) -> MarketDataClient | None:
    """For work that can fall back to cached prices when Alpaca isn't connected."""
    try:
        return connections.market_data_for(db, user.id)
    except BrokerNotConfiguredError:
        return None


def get_optional_news_client(user: CurrentUser, db: DbSession) -> NewsClient | None:
    try:
        return connections.news_for(db, user.id)
    except BrokerNotConfiguredError:
        return None


OptionalBroker = Annotated[BrokerClient | None, Depends(get_optional_broker)]
OptionalMarketData = Annotated[MarketDataClient | None, Depends(get_optional_market_data)]
OptionalNews = Annotated[NewsClient | None, Depends(get_optional_news_client)]
