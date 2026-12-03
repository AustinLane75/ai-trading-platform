from datetime import datetime

from pydantic import BaseModel


class NewsArticleOut(BaseModel):
    id: int
    headline: str
    summary: str
    source: str
    url: str
    symbols: list[str]
    published_at: datetime


class NewsSyncResult(BaseModel):
    symbols: int
    fetched: int
    new: int
