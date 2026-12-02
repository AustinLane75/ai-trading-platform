"""The broker interface and its Alpaca implementation.

`BrokerClient` is what the rest of the app depends on. `AlpacaBroker` is the real
one; tests use `FakeBroker` (fake.py). This phase is read-only: there is no
method that places an order. That arrives in Phase 3, behind the risk engine.
"""

from collections.abc import Callable
from datetime import UTC, datetime
from functools import lru_cache
from typing import Literal, Protocol, TypeVar

from alpaca.common.exceptions import APIError
from alpaca.trading.client import TradingClient
from alpaca.trading.enums import QueryOrderStatus
from alpaca.trading.requests import GetOrdersRequest, GetPortfolioHistoryRequest

from app.core.config import get_settings
from app.modules.broker.schemas import (
    Account,
    Asset,
    EquityHistory,
    EquityPoint,
    MarketClock,
    Order,
    Position,
)

OrderStatus = Literal["open", "closed", "all"]
T = TypeVar("T")


class BrokerError(Exception):
    """Alpaca was unreachable or rejected the request."""


class BrokerNotConfiguredError(Exception):
    """No Alpaca keys in the environment."""


class BrokerClient(Protocol):
    def get_account(self) -> Account: ...
    def list_positions(self) -> list[Position]: ...
    def list_orders(self, status: OrderStatus, limit: int) -> list[Order]: ...
    def get_equity_history(self, period: str, timeframe: str) -> EquityHistory: ...
    def get_asset(self, symbol: str) -> Asset | None: ...
    def get_clock(self) -> MarketClock: ...


def _f(value: object) -> float:
    return float(value) if value not in (None, "") else 0.0


def _opt(value: object) -> float | None:
    return float(value) if value not in (None, "") else None


class AlpacaBroker:
    def __init__(self, api_key: str, secret_key: str) -> None:
        # paper=True is hard-coded: this client can only ever reach the paper endpoint.
        self._client = TradingClient(api_key, secret_key, paper=True)

    def get_account(self) -> Account:
        a = self._call(self._client.get_account)
        equity, last_equity = _f(a.equity), _f(a.last_equity)
        day_pl = equity - last_equity
        return Account(
            status=str(a.status.value if hasattr(a.status, "value") else a.status),
            currency=a.currency or "USD",
            equity=equity,
            last_equity=last_equity,
            cash=_f(a.cash),
            buying_power=_f(a.buying_power),
            long_market_value=_f(a.long_market_value),
            day_pl=day_pl,
            day_pl_pct=(day_pl / last_equity) if last_equity else 0.0,
            trading_blocked=bool(a.trading_blocked),
            account_blocked=bool(a.account_blocked),
        )

    def list_positions(self) -> list[Position]:
        return [
            Position(
                symbol=p.symbol,
                side=str(p.side.value if hasattr(p.side, "value") else p.side),
                qty=_f(p.qty),
                avg_entry_price=_f(p.avg_entry_price),
                current_price=_f(p.current_price),
                market_value=_f(p.market_value),
                cost_basis=_f(p.cost_basis),
                unrealized_pl=_f(p.unrealized_pl),
                unrealized_pl_pct=_f(p.unrealized_plpc),
                unrealized_intraday_pl=_f(p.unrealized_intraday_pl),
                change_today_pct=_f(p.change_today),
            )
            for p in self._call(self._client.get_all_positions)
        ]

    def list_orders(self, status: OrderStatus, limit: int) -> list[Order]:
        request = GetOrdersRequest(status=QueryOrderStatus(status), limit=limit)
        orders = self._call(lambda: self._client.get_orders(filter=request))
        return [
            Order(
                id=str(o.id),
                client_order_id=o.client_order_id,
                symbol=o.symbol or "",
                side=_enum(o.side),
                type=_enum(o.type or o.order_type),
                status=_enum(o.status),
                time_in_force=_enum(o.time_in_force),
                qty=_opt(o.qty),
                notional=_opt(o.notional),
                filled_qty=_f(o.filled_qty),
                filled_avg_price=_opt(o.filled_avg_price),
                limit_price=_opt(o.limit_price),
                stop_price=_opt(o.stop_price),
                created_at=o.created_at,
                submitted_at=o.submitted_at,
                filled_at=o.filled_at,
            )
            for o in orders
        ]

    def get_equity_history(self, period: str, timeframe: str) -> EquityHistory:
        request = GetPortfolioHistoryRequest(period=period, timeframe=timeframe)
        h = self._call(lambda: self._client.get_portfolio_history(history_filter=request))
        points = [
            EquityPoint(
                timestamp=datetime.fromtimestamp(ts, UTC),
                equity=_f(eq),
                profit_loss=_f(pl),
                profit_loss_pct=_f(pct),
            )
            for ts, eq, pl, pct in zip(
                h.timestamp, h.equity, h.profit_loss, h.profit_loss_pct, strict=False
            )
            if eq is not None
        ]
        return EquityHistory(
            period=period, timeframe=timeframe, base_value=_f(h.base_value), points=points
        )

    def get_asset(self, symbol: str) -> Asset | None:
        try:
            a = self._client.get_asset(symbol)
        except APIError as exc:
            if getattr(exc, "status_code", None) == 404:
                return None
            raise BrokerError(str(exc)) from exc
        except Exception as exc:  # network errors
            raise BrokerError(str(exc)) from exc
        return Asset(
            symbol=a.symbol,
            name=a.name or a.symbol,
            exchange=_enum(a.exchange),
            asset_class=_enum(a.asset_class),
            tradable=bool(a.tradable),
            active=_enum(a.status) == "active",
        )

    def get_clock(self) -> MarketClock:
        c = self._call(self._client.get_clock)
        return MarketClock(
            timestamp=c.timestamp, is_open=c.is_open, next_open=c.next_open, next_close=c.next_close
        )

    @staticmethod
    def _call(fn: Callable[[], T]) -> T:
        """Run an SDK call and turn any failure into BrokerError."""
        try:
            return fn()
        except Exception as exc:  # APIError, timeouts, connection errors
            raise BrokerError(str(exc)) from exc


def _enum(value: object) -> str:
    return str(getattr(value, "value", value) or "")


@lru_cache
def _alpaca_broker(api_key: str, secret_key: str) -> AlpacaBroker:
    return AlpacaBroker(api_key, secret_key)


def get_broker() -> BrokerClient:
    """FastAPI dependency. Tests replace it with a FakeBroker."""
    settings = get_settings()
    if not settings.alpaca_configured:
        raise BrokerNotConfiguredError
    assert settings.alpaca_api_key and settings.alpaca_secret_key  # noqa: S101 - narrowed above
    return _alpaca_broker(
        settings.alpaca_api_key.get_secret_value(), settings.alpaca_secret_key.get_secret_value()
    )
