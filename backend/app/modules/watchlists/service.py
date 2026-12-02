"""Watchlists: which symbols each user follows. Every query is scoped by user_id."""

import uuid

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.modules.broker.client import BrokerClient
from app.modules.watchlists.models import Watchlist, WatchlistSymbol
from app.modules.watchlists.schemas import WatchlistOut

DEFAULT_NAME = "Core universe"
# Liquid ETFs (broad market and sectors) plus large-cap stocks, as agreed in the design.
DEFAULT_SYMBOLS = [
    "SPY", "QQQ", "IWM", "DIA",
    "XLK", "XLF", "XLE", "XLV", "XLY", "XLP", "XLI", "XLU",
    "AAPL", "MSFT", "NVDA", "AMZN", "GOOGL", "META", "TSLA", "JPM",
]  # fmt: skip


class NotFoundError(Exception):
    pass


class InvalidSymbolError(Exception):
    pass


def to_out(watchlist: Watchlist) -> WatchlistOut:
    return WatchlistOut(
        id=watchlist.id, name=watchlist.name, symbols=[s.symbol for s in watchlist.symbols]
    )


def list_for_user(db: Session, user_id: uuid.UUID) -> list[Watchlist]:
    """The user's watchlists, creating the default one on first use."""
    watchlists = list(
        db.scalars(select(Watchlist).where(Watchlist.user_id == user_id).order_by(Watchlist.name))
    )
    if not watchlists:
        default = Watchlist(
            user_id=user_id,
            name=DEFAULT_NAME,
            symbols=[WatchlistSymbol(symbol=s) for s in DEFAULT_SYMBOLS],
        )
        db.add(default)
        db.commit()
        watchlists = [default]
    return watchlists


def get_for_user(db: Session, user_id: uuid.UUID, watchlist_id: uuid.UUID) -> Watchlist:
    watchlist = db.scalar(
        select(Watchlist).where(Watchlist.id == watchlist_id, Watchlist.user_id == user_id)
    )
    if watchlist is None:  # also the answer for someone else's watchlist
        raise NotFoundError
    return watchlist


def add_symbol(
    db: Session, broker: BrokerClient, user_id: uuid.UUID, watchlist_id: uuid.UUID, symbol: str
) -> Watchlist:
    watchlist = get_for_user(db, user_id, watchlist_id)
    asset = broker.get_asset(symbol)
    if asset is None or asset.asset_class != "us_equity" or not asset.tradable or not asset.active:
        raise InvalidSymbolError(f"{symbol} is not a tradable US stock or ETF on Alpaca")
    if symbol not in {s.symbol for s in watchlist.symbols}:
        watchlist.symbols.append(WatchlistSymbol(symbol=symbol))
        db.commit()
    return watchlist


def remove_symbol(
    db: Session, user_id: uuid.UUID, watchlist_id: uuid.UUID, symbol: str
) -> Watchlist:
    watchlist = get_for_user(db, user_id, watchlist_id)
    watchlist.symbols = [s for s in watchlist.symbols if s.symbol != symbol.upper()]
    db.commit()
    return watchlist


def user_symbols(db: Session, user_id: uuid.UUID) -> list[str]:
    return sorted({s.symbol for w in list_for_user(db, user_id) for s in w.symbols})


def all_symbols(db: Session) -> list[str]:
    """Every symbol on anyone's watchlist: what the worker keeps in sync."""
    return sorted(set(db.scalars(select(WatchlistSymbol.symbol).distinct())))
