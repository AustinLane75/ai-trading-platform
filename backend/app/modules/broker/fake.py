"""An in-memory broker with fixed data, for tests and offline development."""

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
        return [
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
            is_open=False,
            next_open=NOW + timedelta(hours=16, minutes=30),
            next_close=NOW + timedelta(hours=23),
        )
