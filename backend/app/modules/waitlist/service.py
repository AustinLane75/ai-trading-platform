"""The waitlist: collect emails from the public landing page.

Abuse controls are deliberately simple and free: a hidden honeypot field, a
per-address limit of signups per hour (in memory, so it resets on restart and
is per API process), and the same friendly answer whether or not the email was
already on the list, so the form can't be used to check who signed up.
"""

import time
from collections import defaultdict, deque
from datetime import UTC, datetime, timedelta

from sqlalchemy import func, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app.modules.waitlist.models import WaitlistSignup
from app.modules.waitlist.schemas import SignupIn, SignupOut, WaitlistSummary

PER_HOUR = 5
THANKS = "Thanks! You're on the list. We'll email you when it opens."

_recent: dict[str, deque[float]] = defaultdict(deque)


class TooManyError(Exception):
    pass


def check_rate(client: str, now: float | None = None) -> None:
    now = time.monotonic() if now is None else now
    hits = _recent[client]
    while hits and now - hits[0] > 3600:
        hits.popleft()
    if len(hits) >= PER_HOUR:
        raise TooManyError
    hits.append(now)


def reset_rate_limits() -> None:
    _recent.clear()


def sign_up(db: Session, body: SignupIn) -> str:
    if body.website:  # honeypot filled: pretend it worked, store nothing
        return THANKS
    db.execute(
        insert(WaitlistSignup)
        .values(email=body.email.strip().lower(), interest=body.interest)
        .on_conflict_do_nothing(index_elements=["email"])
    )
    db.commit()
    return THANKS


def summary(db: Session, limit: int = 200) -> WaitlistSummary:
    total = db.scalar(select(func.count()).select_from(WaitlistSignup)) or 0
    week = (
        db.scalar(
            select(func.count())
            .select_from(WaitlistSignup)
            .where(WaitlistSignup.created_at >= datetime.now(UTC) - timedelta(days=7))
        )
        or 0
    )
    by_interest = {
        (k or "not_given"): v
        for k, v in db.execute(
            select(WaitlistSignup.interest, func.count()).group_by(WaitlistSignup.interest)
        ).all()
    }
    rows = db.scalars(
        select(WaitlistSignup).order_by(WaitlistSignup.created_at.desc()).limit(limit)
    )
    return WaitlistSummary(
        total=total,
        last_7_days=week,
        by_interest=by_interest,
        signups=[
            SignupOut(email=r.email, interest=r.interest, created_at=r.created_at) for r in rows
        ],
    )
