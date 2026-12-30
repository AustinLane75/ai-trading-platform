"""The public waitlist signup, and the owner's view of who signed up."""

from fastapi import APIRouter, HTTPException, Request, status
from sqlalchemy import select

from app.api.deps import CurrentUser, DbSession
from app.core.config import get_settings
from app.modules.auth.models import User
from app.modules.waitlist import service
from app.modules.waitlist.schemas import SignupIn, SignupResult, WaitlistSummary

router = APIRouter(tags=["waitlist"])


@router.post("/waitlist", response_model=SignupResult)
def sign_up(body: SignupIn, request: Request, db: DbSession) -> SignupResult:
    """Public: no sign-in needed. Same answer whether or not the email was already on it."""
    try:
        service.check_rate(request.client.host if request.client else "unknown")
    except service.TooManyError:
        raise HTTPException(
            status.HTTP_429_TOO_MANY_REQUESTS, "Too many signups from here. Try again later."
        ) from None
    return SignupResult(message=service.sign_up(db, body))


def _is_owner(db: DbSession, user: User) -> bool:
    owners = {e.strip().lower() for e in get_settings().owner_emails.split(",") if e.strip()}
    if owners:
        return user.email.lower() in owners
    first = db.scalar(select(User.id).order_by(User.created_at).limit(1))
    return first == user.id


@router.get("/waitlist", response_model=WaitlistSummary)
def list_signups(user: CurrentUser, db: DbSession) -> WaitlistSummary:
    """Owner only: emails are personal data, so other accounts never see them."""
    if not _is_owner(db, user):
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Only the site owner can see signups")
    return service.summary(db)


@router.get("/waitlist/access")
def access(user: CurrentUser, db: DbSession) -> dict[str, bool]:
    return {"owner": _is_owner(db, user)}
