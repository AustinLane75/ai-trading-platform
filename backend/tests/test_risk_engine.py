from dataclasses import replace

from app.modules.risk.engine import OrderIntent, RiskContext, RiskLimits, check_order

LIMITS = RiskLimits(
    max_position_pct=10,
    max_exposure_pct=100,
    max_daily_loss_pct=3,
    max_open_positions=10,
    trading_enabled=True,
)
CTX = RiskContext(
    equity=100_000,
    last_equity=100_000,
    cash=50_000,
    long_market_value=50_000,
    account_blocked=False,
    market_open=True,
    asset_tradable=True,
    open_positions=3,
    strategy_open_positions=1,
    strategy_max_positions=5,
    already_holding_or_ordered=False,
    held_qty=0,
)
BUY = OrderIntent("AAPL", "buy", qty=40, price=200)  # $8,000


def reasons(intent: OrderIntent = BUY, ctx: RiskContext = CTX, limits: RiskLimits = LIMITS):
    result = check_order(intent, ctx, limits)
    assert result.approved == (not result.reasons)
    return result.reasons


def test_normal_buy_is_approved() -> None:
    assert reasons() == []


def test_kill_switch_blocks_buys_but_not_sells() -> None:
    off = replace(LIMITS, trading_enabled=False)
    assert "Kill switch" in reasons(limits=off)[0]
    sell = OrderIntent("AAPL", "sell", 10, 200)
    assert reasons(sell, replace(CTX, held_qty=10), off) == []


def test_position_size_limit() -> None:
    big = OrderIntent("AAPL", "buy", qty=60, price=200)  # $12,000 > 10%
    assert any("exceeds 10%" in r for r in reasons(big))


def test_no_margin_cash_limit() -> None:
    assert any("exceeds cash" in r for r in reasons(ctx=replace(CTX, cash=5_000)))


def test_exposure_limit() -> None:
    ctx = replace(CTX, long_market_value=95_000, cash=100_000)
    assert any("exposure" in r for r in reasons(ctx=ctx))


def test_daily_loss_lockout() -> None:
    ctx = replace(CTX, equity=96_900)  # down 3.1% from yesterday
    assert any("Daily loss" in r for r in reasons(ctx=ctx))
    assert reasons(ctx=replace(CTX, equity=97_100)) == []  # down 2.9%


def test_duplicate_and_position_count_limits() -> None:
    assert any(
        "already holds" in r for r in reasons(ctx=replace(CTX, already_holding_or_ordered=True))
    )
    assert any("open positions" in r for r in reasons(ctx=replace(CTX, open_positions=10)))
    assert any("of 5 positions" in r for r in reasons(ctx=replace(CTX, strategy_open_positions=5)))


def test_market_closed_untradable_blocked_and_zero_qty() -> None:
    assert "The market is closed" in reasons(ctx=replace(CTX, market_open=False))
    assert any("not tradable" in r for r in reasons(ctx=replace(CTX, asset_tradable=False)))
    assert "The Alpaca account is blocked" in reasons(ctx=replace(CTX, account_blocked=True))
    assert "Quantity is below one share" in reasons(OrderIntent("AAPL", "buy", 0, 200))


def test_cannot_sell_more_than_held() -> None:
    sell = OrderIntent("AAPL", "sell", 10, 200)
    assert any("exceeds the 5 shares" in r for r in reasons(sell, replace(CTX, held_qty=5)))


def test_every_failure_is_reported_not_just_the_first() -> None:
    ctx = replace(CTX, cash=0, asset_tradable=False)
    assert len(reasons(ctx=ctx)) >= 2
