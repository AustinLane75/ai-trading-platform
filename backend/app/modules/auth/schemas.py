"""Request and response shapes for the auth endpoints."""

import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict, EmailStr, Field


class Credentials(BaseModel):
    email: EmailStr
    password: str = Field(min_length=12, max_length=128)


class LoginRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=1, max_length=128)


class AccessToken(BaseModel):
    """The short-lived token. The refresh token never appears in a response body:
    it travels only in an httpOnly cookie that page scripts can't read."""

    access_token: str
    token_type: str = "bearer"  # noqa: S105 - not a secret
    expires_in: int = Field(description="Seconds until the access token expires")


class Message(BaseModel):
    message: str


class PasswordChange(BaseModel):
    current_password: str = Field(min_length=1, max_length=128)
    new_password: str = Field(min_length=12, max_length=128)


class AccountDelete(BaseModel):
    password: str = Field(min_length=1, max_length=128)


class SecurityEventOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    kind: str
    ip: str | None
    user_agent: str | None
    created_at: datetime


class UserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    email: EmailStr
    created_at: datetime
