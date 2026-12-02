from fastapi import APIRouter, HTTPException, status

from app.api.deps import CurrentUser, DbSession
from app.core.config import get_settings
from app.modules.auth import service
from app.modules.auth.schemas import Credentials, LoginRequest, RefreshRequest, TokenPair, UserOut

router = APIRouter(tags=["auth"])


@router.post("/auth/register", response_model=UserOut, status_code=status.HTTP_201_CREATED)
def register(body: Credentials, db: DbSession) -> UserOut:
    if not get_settings().allow_registration:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Registration is closed")
    try:
        user = service.register_user(db, body.email, body.password)
    except service.EmailTakenError:
        raise HTTPException(status.HTTP_409_CONFLICT, "An account with this email exists") from None
    return UserOut.model_validate(user)


@router.post("/auth/login", response_model=TokenPair)
def login(body: LoginRequest, db: DbSession) -> TokenPair:
    try:
        user = service.authenticate(db, body.email, body.password)
    except service.AuthError as exc:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, str(exc)) from None
    return service.issue_tokens(db, user.id)


@router.post("/auth/refresh", response_model=TokenPair)
def refresh(body: RefreshRequest, db: DbSession) -> TokenPair:
    try:
        return service.rotate_refresh_token(db, body.refresh_token)
    except service.AuthError as exc:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, str(exc)) from None


@router.post("/auth/logout", status_code=status.HTTP_204_NO_CONTENT)
def logout(body: RefreshRequest, db: DbSession) -> None:
    service.revoke(db, body.refresh_token)


@router.get("/me", response_model=UserOut)
def me(user: CurrentUser) -> UserOut:
    return UserOut.model_validate(user)
