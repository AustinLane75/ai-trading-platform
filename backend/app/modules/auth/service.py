"""Auth logic: registering, signing in, rotating and revoking refresh tokens,
password changes, account deletion and the security event log.

Routers call these functions; they never touch the database directly.
"""

import logging
import uuid
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta

from sqlalchemy import delete, select, update
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.ratelimit import RateLimiter
from app.core.security import (
    create_access_token,
    hash_password,
    hash_token,
    new_refresh_token,
    verify_password,
)
from app.modules.auth.models import RefreshToken, SecurityEvent, User

log = logging.getLogger(__name__)

MAX_FAILED_LOGINS = 5
LOCKOUT = timedelta(minutes=15)
LOCKED_MESSAGE = "Too many failed sign-ins. Try again in 15 minutes."

# Wrong passwords for emails that have no account get the same treatment as real
# accounts, so the lockout can't be used to find out which emails are registered.
_unknown_email_failures = RateLimiter(MAX_FAILED_LOGINS, LOCKOUT.total_seconds())
# Checked against when the email has no account, so both paths take about as long.
_DUMMY_HASH = hash_password("timing-equalizer-not-a-real-password")


class AuthError(Exception):
    """Raised for any failed login or token check. The message is safe to show users."""


class LockedError(AuthError):
    pass


@dataclass
class Client:
    """Who is making the request, for the security log."""

    ip: str | None = None
    user_agent: str | None = None


@dataclass
class IssuedSession:
    access_token: str
    expires_in: int
    refresh_token: str


def _normalize(email: str) -> str:
    return email.strip().lower()


def record(
    db: Session,
    kind: str,
    client: Client,
    user_id: uuid.UUID | None = None,
    email: str | None = None,
) -> None:
    db.add(
        SecurityEvent(
            user_id=user_id,
            kind=kind,
            email=email,
            ip=client.ip,
            user_agent=(client.user_agent or "")[:200] or None,
        )
    )
    db.commit()
    level = logging.INFO if kind in ("login", "register", "logout") else logging.WARNING
    log.log(level, "security event %s user=%s ip=%s", kind, user_id, client.ip)


def register_user(db: Session, email: str, password: str, client: Client) -> None:
    """Create the account. If the email is taken, do nothing, but just as slowly,
    so the response can't reveal whether someone has an account."""
    email = _normalize(email)
    password_hash = hash_password(password)
    if db.scalar(select(User.id).where(User.email == email)) is not None:
        record(db, "register_existing", client, email=email)
        return
    user = User(email=email, password_hash=password_hash)
    db.add(user)
    db.commit()
    record(db, "register", client, user_id=user.id)


def authenticate(db: Session, email: str, password: str, client: Client) -> User:
    email = _normalize(email)
    now = datetime.now(UTC)
    user = db.scalar(select(User).where(User.email == email))
    if user is None:
        verify_password(password, _DUMMY_HASH)
        if not _unknown_email_failures.hit(email):
            raise LockedError(LOCKED_MESSAGE)
        record(db, "login_failed", client, email=email)
        # Same error for "no such user" and "wrong password" so attackers can't probe emails.
        raise AuthError("Incorrect email or password")

    if user.locked_until is not None and user.locked_until > now:
        verify_password(password, _DUMMY_HASH)
        record(db, "login_blocked", client, user_id=user.id)
        raise LockedError(LOCKED_MESSAGE)

    if not verify_password(password, user.password_hash):
        user.failed_logins += 1
        locked = user.failed_logins >= MAX_FAILED_LOGINS
        if locked:
            user.failed_logins = 0
            user.locked_until = now + LOCKOUT
        db.commit()
        record(db, "locked" if locked else "login_failed", client, user_id=user.id)
        raise AuthError("Incorrect email or password")

    user.failed_logins = 0
    user.locked_until = None
    db.commit()
    record(db, "login", client, user_id=user.id)
    return user


def _find_refresh_token(db: Session, refresh_token: str) -> RefreshToken | None:
    return db.scalar(
        select(RefreshToken).where(RefreshToken.token_hash == hash_token(refresh_token))
    )


def issue_tokens(db: Session, user_id: uuid.UUID) -> IssuedSession:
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
    return IssuedSession(
        access_token=access_token, expires_in=expires_in, refresh_token=refresh_token
    )


def rotate_refresh_token(db: Session, refresh_token: str, client: Client) -> IssuedSession:
    """Swap a valid refresh token for a new pair. Each refresh token works only once."""
    stored = _find_refresh_token(db, refresh_token)
    now = datetime.now(UTC)
    if stored is None or stored.expires_at <= now:
        raise AuthError("Session expired, please sign in again")
    if stored.revoked_at is not None:
        # A used token came back: someone may have stolen it. End every session for this user.
        revoke_all(db, stored.user_id)
        record(db, "token_reuse", client, user_id=stored.user_id)
        raise AuthError("Session expired, please sign in again")
    stored.revoked_at = now
    db.commit()
    return issue_tokens(db, stored.user_id)


def revoke(db: Session, refresh_token: str) -> uuid.UUID | None:
    stored = _find_refresh_token(db, refresh_token)
    if stored is not None and stored.revoked_at is None:
        stored.revoked_at = datetime.now(UTC)
        db.commit()
    return stored.user_id if stored is not None else None


def revoke_all(db: Session, user_id: uuid.UUID) -> None:
    db.execute(
        update(RefreshToken)
        .where(RefreshToken.user_id == user_id, RefreshToken.revoked_at.is_(None))
        .values(revoked_at=datetime.now(UTC))
    )
    db.commit()


def change_password(
    db: Session, user: User, current: str, new: str, client: Client
) -> IssuedSession:
    """Set a new password and sign out every other session. Returns a fresh session
    for the device that made the change."""
    if not verify_password(current, user.password_hash):
        record(db, "password_change_failed", client, user_id=user.id)
        raise AuthError("Your current password is incorrect")
    user.password_hash = hash_password(new)
    db.commit()
    revoke_all(db, user.id)
    record(db, "password_changed", client, user_id=user.id)
    return issue_tokens(db, user.id)


def delete_account(db: Session, user: User, password: str, client: Client) -> None:
    """Delete the user and, through cascades, everything they own in our database."""
    if not verify_password(password, user.password_hash):
        record(db, "delete_failed", client, user_id=user.id)
        raise AuthError("Your password is incorrect")
    user_id = user.id
    db.execute(delete(User).where(User.id == user_id))
    db.commit()
    log.warning("security event account_deleted user=%s ip=%s", user_id, client.ip)


def recent_events(db: Session, user_id: uuid.UUID, limit: int = 20) -> list[SecurityEvent]:
    return list(
        db.scalars(
            select(SecurityEvent)
            .where(SecurityEvent.user_id == user_id)
            .order_by(SecurityEvent.created_at.desc())
            .limit(limit)
        )
    )


def is_owner(db: Session, user: User) -> bool:
    """The site owner: anyone in OWNER_EMAILS, or else the first account created."""
    owners = {e.strip().lower() for e in get_settings().owner_emails.split(",") if e.strip()}
    if owners:
        return user.email.lower() in owners
    first = db.scalar(select(User.id).order_by(User.created_at).limit(1))
    return first == user.id


def owner_ids(db: Session) -> list[uuid.UUID]:
    owners = {e.strip().lower() for e in get_settings().owner_emails.split(",") if e.strip()}
    if owners:
        return [u.id for u in db.scalars(select(User)) if u.email.lower() in owners]
    first = db.scalar(select(User.id).order_by(User.created_at).limit(1))
    return [first] if first else []
