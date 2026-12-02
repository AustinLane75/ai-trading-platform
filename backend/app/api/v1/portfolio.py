"""Read-only views of the Alpaca paper account. Nothing here can place an order."""

from typing import Literal

from fastapi import APIRouter, Query

from app.api.deps import Broker, CurrentUser
from app.modules.broker.client import OrderStatus
from app.modules.broker.schemas import Account, EquityHistory, MarketClock, Order, Position

router = APIRouter(tags=["portfolio"])

# Alpaca only accepts daily points for periods over 30 days.
PERIOD_TIMEFRAME = {"1W": "1H", "1M": "1D", "3M": "1D", "6M": "1D", "1A": "1D"}


@router.get("/account", response_model=Account)
def account(_: CurrentUser, broker: Broker) -> Account:
    return broker.get_account()


@router.get("/portfolio/positions", response_model=list[Position])
def positions(_: CurrentUser, broker: Broker) -> list[Position]:
    return broker.list_positions()


@router.get("/portfolio/equity-history", response_model=EquityHistory)
def equity_history(
    _: CurrentUser,
    broker: Broker,
    period: Literal["1W", "1M", "3M", "6M", "1A"] = "1M",
) -> EquityHistory:
    return broker.get_equity_history(period, PERIOD_TIMEFRAME[period])


@router.get("/orders", response_model=list[Order])
def orders(
    _: CurrentUser,
    broker: Broker,
    status: OrderStatus = "all",
    limit: int = Query(50, ge=1, le=500),
) -> list[Order]:
    return broker.list_orders(status, limit)


@router.get("/market/clock", response_model=MarketClock)
def clock(_: CurrentUser, broker: Broker) -> MarketClock:
    return broker.get_clock()
