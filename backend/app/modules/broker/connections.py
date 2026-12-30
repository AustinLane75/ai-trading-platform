"""Which Alpaca account a user trades in.

Every user connects their own free Alpaca paper account, so nobody shares a
balance, positions or a kill switch with anyone else, and market data comes
through each user's own keys. The only exception is the site owner: if they
haven't connected an account, the keys in `.env` are theirs, so a local setup
keeps working unchanged.
"""

import uuid
from dataclasses import dataclass

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.crypto import DecryptError, decrypt, encrypt
from app.core.db import utcnow
from app.modules.auth.models import User
from app.modules.auth.service import is_owner, owner_ids
from app.modules.broker.client import (
    AlpacaBroker,
    BrokerClient,
    BrokerError,
    BrokerNotConfiguredError,
    _alpaca_broker,
)
from app.modules.broker.models import BrokerConnection
from app.modules.market_data.client import MarketDataClient, _alpaca_market_data
from app.modules.news.client import NewsClient, _alpaca_news


@dataclass(frozen=True)
class Keys:
    api_key: str
    secret_key: str
    source: str  # "own" (connected in Settings) or "server" (the owner's .env keys)


class InvalidKeysError(Exception):
    """Alpaca rejected the keys, or they aren't paper trading keys."""


class AccountSwitchError(Exception):
    """A different Alpaca account can't replace one that still has open trades."""


def keys_for(db: Session, user_id: uuid.UUID) -> Keys | None:
    conn = db.get(BrokerConnection, user_id)
    if conn is not None:
        try:
            return Keys(decrypt(conn.api_key_enc), decrypt(conn.secret_key_enc), "own")
        except DecryptError:
            return None  # BROKER_KEYS_SECRET changed: the user has to reconnect
    settings = get_settings()
    user = db.get(User, user_id)
    if user is not None and settings.alpaca_configured and is_owner(db, user):
        assert settings.alpaca_api_key and settings.alpaca_secret_key  # noqa: S101
        return Keys(
            settings.alpaca_api_key.get_secret_value(),
            settings.alpaca_secret_key.get_secret_value(),
            "server",
        )
    return None


def broker_for(db: Session, user_id: uuid.UUID) -> BrokerClient:
    keys = keys_for(db, user_id)
    if keys is None:
        raise BrokerNotConfiguredError
    return _alpaca_broker(keys.api_key, keys.secret_key)


def market_data_for(db: Session, user_id: uuid.UUID) -> MarketDataClient:
    keys = keys_for(db, user_id)
    if keys is None:
        raise BrokerNotConfiguredError
    return _alpaca_market_data(keys.api_key, keys.secret_key, get_settings().alpaca_data_feed)


def news_for(db: Session, user_id: uuid.UUID) -> NewsClient:
    keys = keys_for(db, user_id)
    if keys is None:
        raise BrokerNotConfiguredError
    return _alpaca_news(keys.api_key, keys.secret_key)


def connected_user_ids(db: Session) -> list[uuid.UUID]:
    """Everyone the worker can act for: users with their own account, plus the owner
    when the server has keys."""
    ids = list(db.scalars(select(BrokerConnection.user_id)))
    if get_settings().alpaca_configured:
        ids += [uid for uid in owner_ids(db) if uid not in ids]
    return ids


def verify_keys(api_key: str, secret_key: str) -> str:
    """Ask Alpaca's paper API who these keys belong to. Returns the account number.
    Tests replace this function."""
    try:
        account = AlpacaBroker(api_key, secret_key).get_account()
    except BrokerError as exc:
        status = getattr(exc.__cause__, "status_code", None)
        if status in (401, 403):
            raise InvalidKeysError(
                "Alpaca didn't accept these keys. Check that they're paper trading keys "
                "and were copied in full."
            ) from exc
        raise InvalidKeysError("Couldn't reach Alpaca to check the keys. Try again.") from exc
    return account.account_number


def connect(db: Session, user_id: uuid.UUID, api_key: str, secret_key: str) -> BrokerConnection:
    from app.modules.execution.models import StrategyPosition  # avoid an import cycle

    account_number = verify_keys(api_key, secret_key)
    conn = db.get(BrokerConnection, user_id)
    if conn is not None and conn.account_number != account_number:
        open_trades = db.scalar(
            select(StrategyPosition.id)
            .where(StrategyPosition.user_id == user_id, StrategyPosition.status == "open")
            .limit(1)
        )
        if open_trades is not None:
            raise AccountSwitchError(
                "Your strategies still hold positions in the connected Alpaca account. "
                "Close them (kill switch with sell everything) before switching accounts."
            )
    if conn is None:
        conn = BrokerConnection(user_id=user_id)
        db.add(conn)
    conn.api_key_enc = encrypt(api_key)
    conn.secret_key_enc = encrypt(secret_key)
    conn.account_number = account_number
    conn.key_hint = api_key[-4:]
    conn.verified_at = utcnow()
    db.commit()
    return conn


def disconnect(db: Session, user_id: uuid.UUID) -> int:
    """Forget the keys and pause the user's running strategies. Returns how many were paused."""
    from app.modules.strategies.models import Strategy  # avoid an import cycle

    conn = db.get(BrokerConnection, user_id)
    if conn is None:
        return 0
    paused = 0
    for strategy in db.scalars(
        select(Strategy).where(Strategy.user_id == user_id, Strategy.status == "active")
    ):
        strategy.status = "paused"
        paused += 1
    db.delete(conn)
    db.commit()
    return paused
