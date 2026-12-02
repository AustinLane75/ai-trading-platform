import uuid

from fastapi import APIRouter, HTTPException, status

from app.api.deps import Broker, CurrentUser, DbSession
from app.modules.watchlists import service
from app.modules.watchlists.schemas import AddSymbol, WatchlistOut

router = APIRouter(tags=["watchlists"])


@router.get("/watchlists", response_model=list[WatchlistOut])
def list_watchlists(user: CurrentUser, db: DbSession) -> list[WatchlistOut]:
    return [service.to_out(w) for w in service.list_for_user(db, user.id)]


@router.post("/watchlists/{watchlist_id}/symbols", response_model=WatchlistOut)
def add_symbol(
    watchlist_id: uuid.UUID, body: AddSymbol, user: CurrentUser, db: DbSession, broker: Broker
) -> WatchlistOut:
    try:
        watchlist = service.add_symbol(db, broker, user.id, watchlist_id, body.symbol)
    except service.NotFoundError:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Watchlist not found") from None
    except service.InvalidSymbolError as exc:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, str(exc)) from None
    return service.to_out(watchlist)


@router.delete("/watchlists/{watchlist_id}/symbols/{symbol}", response_model=WatchlistOut)
def remove_symbol(
    watchlist_id: uuid.UUID, symbol: str, user: CurrentUser, db: DbSession
) -> WatchlistOut:
    try:
        watchlist = service.remove_symbol(db, user.id, watchlist_id, symbol)
    except service.NotFoundError:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Watchlist not found") from None
    return service.to_out(watchlist)
