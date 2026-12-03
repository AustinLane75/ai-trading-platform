"""Shared FastAPI dependencies."""

from typing import Annotated

from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.core.db import get_db
from app.core.security import decode_access_token
from app.modules.auth.models import User
from app.modules.broker.client import BrokerClient, BrokerNotConfiguredError, get_broker
from app.modules.market_data.client import MarketDataClient, get_market_data
from app.modules.news.client import NewsClient, get_news_client, get_optional_news_client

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


Broker = Annotated[BrokerClient, Depends(get_broker)]
MarketData = Annotated[MarketDataClient, Depends(get_market_data)]


def get_optional_broker() -> BrokerClient | None:
    """For actions that must work even without Alpaca keys, like the kill switch."""
    try:
        return get_broker()
    except BrokerNotConfiguredError:
        return None


OptionalBroker = Annotated[BrokerClient | None, Depends(get_optional_broker)]


def get_optional_market_data() -> MarketDataClient | None:
    """For work that can fall back to cached prices when Alpaca isn't connected."""
    try:
        return get_market_data()
    except BrokerNotConfiguredError:
        return None


OptionalMarketData = Annotated[MarketDataClient | None, Depends(get_optional_market_data)]


NewsFeed = Annotated[NewsClient, Depends(get_news_client)]
OptionalNews = Annotated[NewsClient | None, Depends(get_optional_news_client)]
