import time

from fastapi import APIRouter, HTTPException, Query, status

from app.api.deps import CurrentUser, DbSession, MarketData
from app.modules.market_data import service
from app.modules.market_data.schemas import BarOut, SymbolSummary, SyncResult
from app.modules.watchlists import service as watchlists

router = APIRouter(tags=["market data"])

# Manual syncs are limited so a busy UI can't burn through the free plan's 200 calls/min.
MIN_SECONDS_BETWEEN_SYNCS = 60
_last_sync: dict[str, float] = {}


@router.get("/market/bars/{symbol}", response_model=list[BarOut])
def bars(
    symbol: str, _: CurrentUser, db: DbSession, limit: int = Query(250, ge=1, le=1000)
) -> list[BarOut]:
    """Cached daily bars with indicators, oldest first."""
    result = service.bars_with_indicators(db, symbol, limit)
    if not result:
        raise HTTPException(status.HTTP_404_NOT_FOUND, f"No cached bars for {symbol.upper()} yet")
    return result


@router.get("/market/watchlist-summary", response_model=list[SymbolSummary])
def watchlist_summary(user: CurrentUser, db: DbSession) -> list[SymbolSummary]:
    """Latest close and indicators for every symbol on your watchlists."""
    return service.summarize(db, watchlists.user_symbols(db, user.id))


@router.post("/market/sync", response_model=SyncResult)
def sync(user: CurrentUser, db: DbSession, client: MarketData) -> SyncResult:
    """Download daily bars for your watchlist symbols now (the worker also does this daily)."""
    key = str(user.id)
    waited = time.monotonic() - _last_sync.get(key, float("-inf"))
    if waited < MIN_SECONDS_BETWEEN_SYNCS:
        raise HTTPException(
            status.HTTP_429_TOO_MANY_REQUESTS,
            f"Synced recently; try again in {int(MIN_SECONDS_BETWEEN_SYNCS - waited)}s",
        )
    _last_sync[key] = time.monotonic()
    return service.sync_daily_bars(db, client, watchlists.user_symbols(db, user.id))
