"""Auth logic: registering, logging in, rotating and revoking refresh tokens.

Routers call these functions; they never touch the database directly.
"""

import uuid
from datetime import UTC, datetime, timedelta

from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.security import (
    create_access_token,
    hash_password,
    hash_token,
    new_refresh_token,
    verify_password,
)
from app.modules.auth.models import RefreshToken, User
from app.modules.auth.schemas import TokenPair


class AuthError(Exception):
    """Raised for any failed login or token check. The message is safe to show users."""


class EmailTakenError(Exception):
    pass


def _normalize(email: str) -> str:
    return email.strip().lower()


def register_user(db: Session, email: str, password: str) -> User:
    email = _normalize(email)
    if db.scalar(select(User).where(User.email == email)) is not None:
        raise EmailTakenError
    user = User(email=email, password_hash=hash_password(password))
    db.add(user)
    db.commit()
    return user


def authenticate(db: Session, email: str, password: str) -> User:
    user = db.scalar(select(User).where(User.email == _normalize(email)))
    # Same error for "no such user" and "wrong password" so attackers can't probe emails.
    if user is None or not verify_password(password, user.password_hash):
        raise AuthError("Incorrect email or password")
    return user


def _find_refresh_token(db: Session, refresh_token: str) -> RefreshToken | None:
    return db.scalar(
        select(RefreshToken).where(RefreshToken.token_hash == hash_token(refresh_token))
    )


def issue_tokens(db: Session, user_id: uuid.UUID) -> TokenPair:
    access_token, expires_in = create_access_token(user_id)
    refresh_token = new_refresh_token()
    db.add(
        RefreshToken(
            user_id=user_id,
            token_hash=hash_token(refresh_token),
            expires_at=datetime.now(UTC) + timedelta(days=get_settings().refresh_token_days),
        )
    )
    db.commit()
    return TokenPair(access_token=access_token, refresh_token=refresh_token, expires_in=expires_in)


def rotate_refresh_token(db: Session, refresh_token: str) -> TokenPair:
    """Swap a valid refresh token for a new pair. Each refresh token works only once."""
    stored = _find_refresh_token(db, refresh_token)
    now = datetime.now(UTC)
    if stored is None or stored.expires_at <= now:
        raise AuthError("Session expired, please sign in again")
    if stored.revoked_at is not None:
        # A used token came back: someone may have stolen it. End every session for this user.
        revoke_all(db, stored.user_id)
        raise AuthError("Session expired, please sign in again")
    stored.revoked_at = now
    db.commit()
    return issue_tokens(db, stored.user_id)


def revoke(db: Session, refresh_token: str) -> None:
    stored = _find_refresh_token(db, refresh_token)
    if stored is not None and stored.revoked_at is None:
        stored.revoked_at = datetime.now(UTC)
        db.commit()


def revoke_all(db: Session, user_id: uuid.UUID) -> None:
    db.execute(
        update(RefreshToken)
        .where(RefreshToken.user_id == user_id, RefreshToken.revoked_at.is_(None))
        .values(revoked_at=datetime.now(UTC))
    )
    db.commit()
