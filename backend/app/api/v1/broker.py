"""Connecting the signed-in user's own Alpaca paper account."""

from datetime import datetime
from typing import Literal

from fastapi import APIRouter, HTTPException, status
from pydantic import BaseModel, Field

from app.api.deps import CurrentUser, DbSession
from app.modules.broker import connections
from app.modules.broker.models import BrokerConnection

router = APIRouter(tags=["broker"])


class ConnectionOut(BaseModel):
    connected: bool
    # "own": connected in Settings. "server": the site owner using the keys in .env.
    source: Literal["own", "server"] | None = None
    account_number: str | None = None
    key_hint: str | None = None  # last 4 characters of the key ID, never the secret
    verified_at: datetime | None = None


class ConnectIn(BaseModel):
    api_key_id: str = Field(min_length=10, max_length=64, pattern=r"^[A-Za-z0-9]+$")
    secret_key: str = Field(min_length=20, max_length=128, pattern=r"^[A-Za-z0-9]+$")


class DisconnectOut(BaseModel):
    paused_strategies: int


def _out(db: DbSession, user: CurrentUser) -> ConnectionOut:
    conn = db.get(BrokerConnection, user.id)
    if conn is not None:
        return ConnectionOut(
            connected=True,
            source="own",
            account_number=conn.account_number,
            key_hint=conn.key_hint,
            verified_at=conn.verified_at,
        )
    keys = connections.keys_for(db, user.id)
    return ConnectionOut(connected=keys is not None, source=keys.source if keys else None)


@router.get("/me/broker", response_model=ConnectionOut)
def get_connection(user: CurrentUser, db: DbSession) -> ConnectionOut:
    return _out(db, user)


@router.put("/me/broker", response_model=ConnectionOut)
def connect(body: ConnectIn, user: CurrentUser, db: DbSession) -> ConnectionOut:
    """Check the keys with Alpaca's paper API, then store them encrypted."""
    try:
        connections.connect(db, user.id, body.api_key_id.strip(), body.secret_key.strip())
    except connections.InvalidKeysError as exc:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, str(exc)) from None
    except connections.AccountSwitchError as exc:
        raise HTTPException(status.HTTP_409_CONFLICT, str(exc)) from None
    return _out(db, user)


@router.delete("/me/broker", response_model=DisconnectOut)
def disconnect(user: CurrentUser, db: DbSession) -> DisconnectOut:
    """Forget the keys. Running strategies are paused, since they can't trade without them."""
    return DisconnectOut(paused_strategies=connections.disconnect(db, user.id))
