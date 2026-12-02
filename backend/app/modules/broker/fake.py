"""An in-memory broker with fixed data, for tests and offline development."""

import itertools
from datetime import UTC, datetime, timedelta

from app.modules.broker.client import BrokerError, OrderStatus
from app.modules.broker.schemas import (
    Account,
    Asset,
    EquityHistory,
    EquityPoint,
    MarketClock,
    Order,
    Position,
)

NOW = datetime(2026, 12, 1, 21, 0, tzinfo=UTC)
OPEN_STATUSES = ("new", "accepted", "held", "pending_new", "partially_filled")


class FakeBroker:
    def __init__(self) -> None:
        self.assets = {
            "SPY": Asset(
                symbol="SPY",
                name="SPDR S&P 500 ETF",
                exchange="ARCA",
                asset_class="us_equity",
                tradable=True,
                active=True,
            ),
            "AAPL": Asset(
                symbol="AAPL",
                name="Apple Inc.",
                exchange="NASDAQ",
                asset_class="us_equity",
                tradable=True,
                active=True,
            ),
            "DELISTED": Asset(
                symbol="DELISTED",
                name="Gone Corp",
                exchange="NYSE",
                asset_class="us_equity",
                tradable=False,
                active=False,
            ),
        }
        self.fail = False
        self.positions: list[Position] = [
            Position(
                symbol="SPY",
                side="long",
                qty=15,
                avg_entry_price=650.0,
                current_price=683.33,
                market_value=10_250.0,
                cost_basis=9_750.0,
                unrealized_pl=500.0,
                unrealized_pl_pct=0.0513,
                unrealized_intraday_pl=120.0,
                change_today_pct=0.0118,
            )
        ]
        self.market_open = False
        # Orders placed through the order methods, keyed by client_order_id.
        self.placed: dict[str, Order] = {}
        self.fill_price: dict[str, float] = {"SPY": 683.33, "AAPL": 230.0}
        self.auto_fill = True
        self._ids = itertools.count(1)

    def _check(self) -> None:
        if self.fail:
            raise BrokerError("simulated outage")

    def get_account(self) -> Account:
        self._check()
        return Account(
            status="ACTIVE",
            currency="USD",
            equity=101_250.0,
            last_equity=100_750.0,
            cash=91_000.0,
            buying_power=182_000.0,
            long_market_value=10_250.0,
            day_pl=500.0,
            day_pl_pct=500.0 / 100_750.0,
            trading_blocked=False,
            account_blocked=False,
        )

    def list_positions(self) -> list[Position]:
        self._check()
        return list(self.positions)

    def list_orders(self, status: OrderStatus, limit: int) -> list[Order]:
        self._check()
        order = Order(
            id="o-1",
            client_order_id="c-1",
            symbol="SPY",
            side="buy",
            type="market",
            status="filled",
            time_in_force="day",
            qty=15,
            notional=None,
            filled_qty=15,
            filled_avg_price=650.0,
            limit_price=None,
            stop_price=None,
            created_at=NOW - timedelta(days=5),
            submitted_at=NOW - timedelta(days=5),
            filled_at=NOW - timedelta(days=5),
        )
        orders = [order] if status in ("closed", "all") else []
        return orders[:limit]

    def get_equity_history(self, period: str, timeframe: str) -> EquityHistory:
        self._check()
        points = [
            EquityPoint(
                timestamp=NOW - timedelta(days=4 - i),
                equity=100_000.0 + 300 * i,
                profit_loss=300.0 * i,
                profit_loss_pct=0.003 * i,
            )
            for i in range(5)
        ]
        return EquityHistory(
            period=period, timeframe=timeframe, base_value=100_000.0, points=points
        )

    def get_asset(self, symbol: str) -> Asset | None:
        self._check()
        return self.assets.get(symbol)

    def get_clock(self) -> MarketClock:
        self._check()
        return MarketClock(
            timestamp=NOW,
            is_open=self.market_open,
            next_open=NOW + timedelta(hours=16, minutes=30),
            next_close=NOW + timedelta(hours=23),
        )

    # Orders. Market orders fill instantly at fill_price unless auto_fill is False.

    def _new_order(
        self,
        symbol: str,
        qty: int,
        side: str,
        type_: str,
        tif: str,
        client_order_id: str,
        stop_price: float | None = None,
    ) -> Order:
        self._check()
        if client_order_id in self.placed:
            raise BrokerError("client_order_id must be unique")
        filled = type_ == "market" and self.auto_fill
        price = self.fill_price.get(symbol, 100.0)
        order = Order(
            id=f"fake-{next(self._ids)}",
            client_order_id=client_order_id,
            symbol=symbol,
            side=side,
            type=type_,
            status="filled" if filled else "new",
            time_in_force=tif,
            qty=qty,
            notional=None,
            filled_qty=qty if filled else 0,
            filled_avg_price=price if filled else None,
            limit_price=None,
            stop_price=stop_price,
            created_at=NOW,
            submitted_at=NOW,
            filled_at=NOW if filled else None,
        )
        self.placed[client_order_id] = order
        return order

    def submit_market_order(self, symbol: str, qty: int, side: str, client_order_id: str) -> Order:
        return self._new_order(symbol, qty, side, "market", "day", client_order_id)

    def submit_stop_order(
        self, symbol: str, qty: int, stop_price: float, client_order_id: str
    ) -> Order:
        return self._new_order(symbol, qty, "sell", "stop", "gtc", client_order_id, stop_price)

    def get_order_by_client_id(self, client_order_id: str) -> Order | None:
        self._check()
        return self.placed.get(client_order_id)

    def set_status(self, client_order_id: str, status: str, price: float | None = None) -> None:
        """Test helper: move an order to a new status, filling it if asked."""
        o = self.placed[client_order_id]
        update: dict = {"status": status}
        if status == "filled":
            update |= {
                "filled_qty": o.qty,
                "filled_avg_price": price or self.fill_price.get(o.symbol, 100.0),
                "filled_at": NOW,
            }
        self.placed[client_order_id] = o.model_copy(update=update)

    def cancel_order(self, order_id: str) -> None:
        self._check()
        for key, o in self.placed.items():
            if o.id == order_id and o.status in OPEN_STATUSES:
                self.placed[key] = o.model_copy(update={"status": "canceled"})

    def cancel_all_orders(self) -> int:
        self._check()
        open_ = [o for o in self.placed.values() if o.status in OPEN_STATUSES]
        for o in open_:
            self.cancel_order(o.id)
        return len(open_)

    def close_all_positions(self) -> int:
        self._check()
        self.cancel_all_orders()
        return len(self.list_positions())
