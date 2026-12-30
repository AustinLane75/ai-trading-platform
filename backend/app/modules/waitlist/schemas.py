from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, EmailStr, Field

Interest = Literal["learning", "automating", "testing_ideas", "other"]


class SignupIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    email: EmailStr
    interest: Interest | None = None
    # Hidden on the form. People never fill it in; simple bots do.
    website: str = Field("", max_length=200)


class SignupResult(BaseModel):
    ok: bool = True
    message: str


class SignupOut(BaseModel):
    email: str
    interest: str | None
    created_at: datetime


class WaitlistSummary(BaseModel):
    total: int
    last_7_days: int
    by_interest: dict[str, int]
    signups: list[SignupOut]
