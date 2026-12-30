"""Sign-up, sign-in, sessions, password change and account deletion.

Sessions: the access token (15 minutes) is returned in the body and kept in memory
by the web app. The refresh token (7 days) is set as an httpOnly, SameSite=Strict
cookie scoped to /api/v1/auth, so page scripts can never read it.

CSRF: the two endpoints that act on the cookie (refresh, logout) also require an
`X-CSRF-Protection` header. Another site can't add a custom header to a request
to us without a CORS preflight, which our CORS settings refuse, and SameSite=Strict
already keeps the browser from sending the cookie from other sites.
"""

from typing import Annotated

from fastapi import APIRouter, Cookie, Header, HTTPException, Request, Response, status

from app.api.deps import CurrentUser, DbSession
from app.core.config import get_settings
from app.core.ratelimit import RateLimiter
from app.modules.auth import service
from app.modules.auth.schemas import (
    AccessToken,
    AccountDelete,
    Credentials,
    LoginRequest,
    Message,
    PasswordChange,
    SecurityEventOut,
    UserOut,
)

router = APIRouter(tags=["auth"])

REFRESH_COOKIE = "atp_refresh"
COOKIE_PATH = "/api/v1/auth"
CSRF_HEADER = "X-CSRF-Protection"
REGISTERED = "If this email is new, your account is ready. Sign in to continue."

# Per network address. Separate from the per-account lockout in the service.
_login_limiter = RateLimiter(30, 15 * 60)
_register_limiter = RateLimiter(10, 60 * 60)


def _client(request: Request) -> service.Client:
    return service.Client(
        ip=request.client.host if request.client else None,
        user_agent=request.headers.get("user-agent"),
    )


def _limit(limiter: RateLimiter, request: Request) -> None:
    if not limiter.hit(request.client.host if request.client else "unknown"):
        raise HTTPException(
            status.HTTP_429_TOO_MANY_REQUESTS, "Too many attempts from here. Try again later."
        )


def _require_csrf_header(value: str | None) -> None:
    if value != "1":
        raise HTTPException(status.HTTP_403_FORBIDDEN, f"Missing {CSRF_HEADER} header")


def _start_session(response: Response, issued: service.IssuedSession) -> AccessToken:
    settings = get_settings()
    response.set_cookie(
        REFRESH_COOKIE,
        issued.refresh_token,
        max_age=settings.refresh_token_days * 24 * 3600,
        path=COOKIE_PATH,
        httponly=True,
        secure=settings.secure_cookies,
        samesite="strict",
    )
    response.headers["Cache-Control"] = "no-store"
    return AccessToken(access_token=issued.access_token, expires_in=issued.expires_in)


def _end_session(response: Response) -> None:
    settings = get_settings()
    response.delete_cookie(
        REFRESH_COOKIE,
        path=COOKIE_PATH,
        httponly=True,
        secure=settings.secure_cookies,
        samesite="strict",
    )


@router.post("/auth/register", response_model=Message, status_code=status.HTTP_201_CREATED)
def register(body: Credentials, request: Request, db: DbSession) -> Message:
    """Same answer whether or not the email already has an account."""
    if not get_settings().allow_registration:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Registration is closed")
    _limit(_register_limiter, request)
    service.register_user(db, body.email, body.password, _client(request))
    return Message(message=REGISTERED)


@router.post("/auth/login", response_model=AccessToken)
def login(body: LoginRequest, request: Request, response: Response, db: DbSession) -> AccessToken:
    _limit(_login_limiter, request)
    try:
        user = service.authenticate(db, body.email, body.password, _client(request))
    except service.LockedError as exc:
        raise HTTPException(status.HTTP_429_TOO_MANY_REQUESTS, str(exc)) from None
    except service.AuthError as exc:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, str(exc)) from None
    return _start_session(response, service.issue_tokens(db, user.id))


@router.post("/auth/refresh", response_model=AccessToken)
def refresh(
    request: Request,
    response: Response,
    db: DbSession,
    atp_refresh: Annotated[str | None, Cookie()] = None,
    x_csrf_protection: Annotated[str | None, Header()] = None,
) -> AccessToken:
    _require_csrf_header(x_csrf_protection)
    if not atp_refresh:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Not signed in")
    try:
        issued = service.rotate_refresh_token(db, atp_refresh, _client(request))
    except service.AuthError as exc:
        _end_session(response)
        raise HTTPException(
            status.HTTP_401_UNAUTHORIZED,
            str(exc),
            headers={"set-cookie": response.headers["set-cookie"]},
        ) from None
    return _start_session(response, issued)


@router.post("/auth/logout", status_code=status.HTTP_204_NO_CONTENT)
def logout(
    request: Request,
    response: Response,
    db: DbSession,
    atp_refresh: Annotated[str | None, Cookie()] = None,
    x_csrf_protection: Annotated[str | None, Header()] = None,
) -> None:
    _require_csrf_header(x_csrf_protection)
    if atp_refresh:
        user_id = service.revoke(db, atp_refresh)
        if user_id is not None:
            service.record(db, "logout", _client(request), user_id=user_id)
    _end_session(response)


@router.post("/auth/password", response_model=AccessToken)
def change_password(
    body: PasswordChange, request: Request, response: Response, user: CurrentUser, db: DbSession
) -> AccessToken:
    """Signs out every other device and starts a fresh session here."""
    _limit(_login_limiter, request)
    try:
        issued = service.change_password(
            db, user, body.current_password, body.new_password, _client(request)
        )
    except service.AuthError as exc:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, str(exc)) from None
    return _start_session(response, issued)


@router.post("/auth/delete-account", status_code=status.HTTP_204_NO_CONTENT)
def delete_account(
    body: AccountDelete, request: Request, response: Response, user: CurrentUser, db: DbSession
) -> None:
    _limit(_login_limiter, request)
    try:
        service.delete_account(db, user, body.password, _client(request))
    except service.AuthError as exc:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, str(exc)) from None
    _end_session(response)


@router.get("/me", response_model=UserOut)
def me(user: CurrentUser) -> UserOut:
    return UserOut.model_validate(user)


@router.get("/me/security-events", response_model=list[SecurityEventOut])
def security_events(user: CurrentUser, db: DbSession) -> list[SecurityEventOut]:
    return [SecurityEventOut.model_validate(e) for e in service.recent_events(db, user.id)]
