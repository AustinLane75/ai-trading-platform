"""Fetch headlines into the database and read them back.

News is for people (and the briefing) to read. It is deliberately not an input
to the trading rules: old headlines can't be replayed reliably in a backtest,
so a news-driven rule could never be tested honestly.
"""

from datetime import UTC, datetime, timedelta

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app.modules.news.client import NewsClient
from app.modules.news.models import NewsArticle
from app.modules.news.schemas import NewsArticleOut, NewsSyncResult

# Alpaca takes a comma-separated symbol list; keep each request's URL modest.
BATCH = 20
LOOKBACK = timedelta(days=3)
PER_BATCH_LIMIT = 50


def sync_news(
    db: Session, client: NewsClient, symbols: list[str], now: datetime | None = None
) -> NewsSyncResult:
    """Fetch recent headlines for these symbols. Articles already stored are skipped
    (insert ... on conflict do nothing), so running it often is harmless."""
    now = now or datetime.now(UTC)
    symbols = sorted(set(symbols))
    fetched = new = 0
    for i in range(0, len(symbols), BATCH):
        items = client.get_news(symbols[i : i + BATCH], now - LOOKBACK, PER_BATCH_LIMIT)
        fetched += len(items)
        if not items:
            continue
        rows = [
            {
                "id": n.id,
                "headline": n.headline[:1000],
                "summary": n.summary[:4000],
                "source": n.source[:64],
                "url": n.url,
                "symbols": [s for s in n.symbols if len(s) <= 16],
                "published_at": n.created_at,
                "fetched_at": now,
            }
            for n in items
        ]
        result = db.execute(
            insert(NewsArticle)
            .values(rows)
            .on_conflict_do_nothing(index_elements=["id"])
            .returning(NewsArticle.id)
        )
        new += len(result.all())
    db.commit()
    return NewsSyncResult(symbols=len(symbols), fetched=fetched, new=new)


def recent_news(
    db: Session,
    symbols: list[str],
    since: datetime | None = None,
    limit: int = 50,
) -> list[NewsArticleOut]:
    """Newest headlines mentioning any of these symbols."""
    if not symbols:
        return []
    query = select(NewsArticle).where(NewsArticle.symbols.overlap(symbols))
    if since is not None:
        query = query.where(NewsArticle.published_at >= since)
    rows = db.scalars(query.order_by(NewsArticle.published_at.desc()).limit(limit))
    return [
        NewsArticleOut(
            id=r.id,
            headline=r.headline,
            summary=r.summary,
            source=r.source,
            url=r.url,
            symbols=[s for s in r.symbols if s in symbols] or r.symbols,
            published_at=r.published_at,
        )
        for r in rows
    ]
