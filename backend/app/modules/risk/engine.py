"""The risk engine: the last check before any order reaches the broker.

`check_order` is a pure function of the order and a snapshot of the account.
It knows nothing about strategies or AI; a strategy can only propose an order,
and this decides. Buys must pass every check. Sells only reduce risk, so they
are blocked only when they would sell more than is held.
"""

from dataclasses import dataclass, field


@dataclass(frozen=True)
class OrderIntent:
    symbol: str
    side: str  # "buy" | "sell"
    qty: int
    price: float


@dataclass(frozen=True)
class RiskLimits:
    max_position_pct: float
    max_exposure_pct: float
    max_daily_loss_pct: float
    max_open_positions: int
    trading_enabled: bool


@dataclass(frozen=True)
class RiskContext:
    equity: float
    last_equity: float
    cash: float
    long_market_value: float
    account_blocked: bool
    market_open: bool
    asset_tradable: bool
    open_positions: int  # across the whole account
    strategy_open_positions: int
    strategy_max_positions: int
    already_holding_or_ordered: bool  # this strategy already has this symbol
    held_qty: int = 0


@dataclass(frozen=True)
class RiskResult:
    approved: bool
    reasons: list[str] = field(default_factory=list)


def daily_loss_pct(ctx: RiskContext) -> float:
    if ctx.last_equity <= 0:
        return 0.0
    return max((ctx.last_equity - ctx.equity) / ctx.last_equity * 100, 0.0)


def check_order(intent: OrderIntent, ctx: RiskContext, limits: RiskLimits) -> RiskResult:
    problems: list[str] = []

    if intent.qty < 1:
        problems.append("Quantity is below one share")
    if ctx.account_blocked:
        problems.append("The Alpaca account is blocked")
    if not ctx.market_open:
        problems.append("The market is closed")

    if intent.side == "sell":
        if intent.qty > ctx.held_qty:
            problems.append(f"Sell of {intent.qty} exceeds the {ctx.held_qty} shares held")
        return RiskResult(approved=not problems, reasons=problems)

    value = intent.qty * intent.price
    if not limits.trading_enabled:
        problems.append("Kill switch is on: new buys are blocked")
    if not ctx.asset_tradable:
        problems.append(f"{intent.symbol} is not tradable")
    if ctx.already_holding_or_ordered:
        problems.append(f"Strategy already holds or has an order for {intent.symbol}")
    loss = daily_loss_pct(ctx)
    if loss >= limits.max_daily_loss_pct:
        problems.append(f"Daily loss {loss:.2f}% reached the {limits.max_daily_loss_pct:g}% limit")
    if ctx.equity > 0 and value > ctx.equity * limits.max_position_pct / 100:
        problems.append(f"Position ${value:,.0f} exceeds {limits.max_position_pct:g}% of equity")
    if ctx.long_market_value + value > ctx.equity * limits.max_exposure_pct / 100:
        problems.append(f"Total exposure would exceed {limits.max_exposure_pct:g}% of equity")
    if value > ctx.cash:
        problems.append(f"Order ${value:,.0f} exceeds cash ${ctx.cash:,.0f} (no margin allowed)")
    if ctx.open_positions >= limits.max_open_positions:
        problems.append(f"Account already has {ctx.open_positions} open positions")
    if ctx.strategy_open_positions >= ctx.strategy_max_positions:
        problems.append(
            f"Strategy already has {ctx.strategy_open_positions} of "
            f"{ctx.strategy_max_positions} positions"
        )
    return RiskResult(approved=not problems, reasons=problems)
