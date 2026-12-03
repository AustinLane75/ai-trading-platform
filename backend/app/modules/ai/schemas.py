"""Shapes for AI requests and answers.

The `AI…` models are what we ask the model to fill in. They have no limits on
purpose: the model's answer is then checked by the real `TrendPullbackConfig`,
so the AI can never produce settings the rest of the app would reject.
"""

import uuid
from datetime import date, datetime

from pydantic import BaseModel, ConfigDict, Field

from app.modules.strategies.schemas import StrategyConfig


class AIStrategySettings(BaseModel):
    model_config = ConfigDict(extra="forbid")

    sma_fast: int
    sma_slow: int
    rsi_period: int
    rsi_entry_max: float
    require_macd_rising: bool
    min_down_days: int
    rsi_exit: float
    exit_below_sma_fast: bool
    exit_below_sma_slow: bool
    max_holding_days: int
    stop_atr_multiple: float
    risk_per_trade_pct: float
    max_positions: int


class AIStrategyProposal(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str = Field(description="Short strategy name, at most 60 characters")
    summary: str = Field(description="Two or three plain-English sentences on how it trades")
    reasoning: list[str] = Field(description="Why each important setting was chosen")
    unsupported: list[str] = Field(
        description="Anything the user asked for that this template cannot do"
    )
    settings: AIStrategySettings


class AIExplanation(BaseModel):
    model_config = ConfigDict(extra="forbid")

    summary: str = Field(description="Two or three plain-English sentences")
    points: list[str] = Field(description="Up to four short supporting points")


class DraftRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    prompt: str = Field(min_length=10, max_length=2000)


class StrategyDraft(BaseModel):
    """A validated proposal. Nothing is saved until the user chooses to."""

    name: str
    summary: str
    reasoning: list[str]
    unsupported: list[str]
    config: StrategyConfig
    model: str


class Explanation(BaseModel):
    summary: str
    points: list[str]
    model: str


class AIStatus(BaseModel):
    configured: bool
    model: str
    used_today: int
    daily_limit: int


class DecisionRef(BaseModel):
    decision_id: uuid.UUID


class AINewsNote(BaseModel):
    model_config = ConfigDict(extra="forbid")

    symbol: str
    note: str = Field(description="One or two sentences on what the headlines say")
    article_ids: list[int] = Field(description="ids of the articles this note is based on")


class AIBriefing(BaseModel):
    model_config = ConfigDict(extra="forbid")

    headline: str = Field(description="One sentence summing up the day for this account")
    account: list[str] = Field(description="Up to three points on the account and holdings")
    activity: list[str] = Field(description="Up to four points on the strategies' decisions")
    news: list[AINewsNote] = Field(description="Up to six symbols with notable news")


class BriefingArticle(BaseModel):
    id: int
    headline: str
    source: str
    url: str


class BriefingNews(BaseModel):
    symbol: str
    note: str
    articles: list[BriefingArticle]


class BriefingOut(BaseModel):
    day: date
    headline: str
    account: list[str]
    activity: list[str]
    news: list[BriefingNews]
    model: str
    created_at: datetime
