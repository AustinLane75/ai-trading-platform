# Architecture

The full design review (spec concerns, verified Alpaca and OpenAI capabilities, database design, API plan, security and risk plan, roadmap) lives in the project doc: [AI Trading Platform: Spec Review & Proposed Architecture](https://claude.ai/artifact/NEjYRqi63QZ1QgvbtWYLvM). This file keeps the decisions that shape the code.

## Shape

A **modular monolith plus one background worker**:

- **web**: React app. Talks only to the API over REST (`/api/v1`) with Bearer tokens. A React Native app can reuse the same API later.
- **api**: FastAPI. Serves the screens. It never places orders.
- **worker**: the same Python codebase run as a scheduler (`python -m app.worker`). Today it refreshes daily bars after the close. It is the only process that can send orders, and only after the risk engine approves them.
- **db**: PostgreSQL, the only stateful store.

Modules live in `backend/app/modules/<name>/` and talk to each other through their `service.py` functions, never each other's tables directly. Any module can become its own service later without rewriting its callers.

## Decisions so far

| # | Decision | Why |
| --- | --- | --- |
| 1 | Modular monolith, not microservices | One person, one machine: fewer moving parts, easier to learn and debug |
| 2 | Synchronous SQLAlchemy 2.0 + psycopg 3 | Simpler than async; FastAPI runs sync endpoints in a thread pool |
| 3 | UUID primary keys, `user_id` on every user-owned row | Multi-user isolation later without a rewrite |
| 4 | JWT access token (15 min) + rotating refresh token (7 days, stored hashed) | Works for the web app now and mobile apps later |
| 5 | Paper mode enforced by config type (`Literal["paper"]`) | Live trading cannot be switched on by accident |
| 6 | AI proposes, deterministic code decides, risk engine approves | AI output is not reproducible and must never place orders |
| 7 | Tests run against real PostgreSQL built from the migrations | A broken migration fails the tests |
| 8 | Our own `BrokerClient` / `MarketDataClient` interfaces wrap alpaca-py | Tests use fakes; the rest of the code never imports the SDK; another broker can be added later |
| 9 | Alpaca client hard-coded to `paper=True`; the API has no order endpoint, only the worker places orders | Nothing a browser sends can place an order directly |
| 10 | Daily bars, split- and dividend-adjusted, re-downloaded for a 2-year window on each sync | Adjusted history changes after corporate actions; a full window keeps the cache correct and fits the free plan's limits |
| 11 | Indicators are pure functions that only look backwards (tested) | The same code will run in backtests without look-ahead bias |
| 12 | Equity chart comes from Alpaca's portfolio history endpoint | Accurate from day one, no snapshot job needed yet |
| 13 | Strategy rules are pure functions of bars (`engine/rules.py`) | The same code runs live and in Phase 4 backtests, tested for no look-ahead |
| 14 | Signals on the daily close, orders after the next open | Daily bars are only final after the close; market orders never sit queued overnight |
| 15 | Simple market entry, then a separate GTC stop once filled (not bracket orders) | Alpaca's docs don't clearly specify bracket time-in-force rules for paper; separate orders are fully documented and easy to reconcile |
| 16 | Risk engine is a pure function `check_order(intent, account, limits)`; buys must pass every rule, sells only need shares to sell | Easy to test exhaustively; it knows nothing about strategies or AI, so neither can talk it out of a rule |
| 17 | Order rows are saved before sending, with a deterministic `client_order_id`; reconcile looks orders up by that id | A crash mid-send never causes a second order |
| 18 | One live position per strategy and symbol, enforced by a partial unique index | Duplicate protection holds even if two jobs ever overlap |
| 19 | Kill switch keeps stop-losses in place unless you also choose "sell everything" | Halting new trades shouldn't leave held positions unprotected |
| 20 | Strategy configs are versioned and immutable; each decision records its version | Every trade traces back to the exact rules that made it |
| 21 | Backtests call the live rule and risk functions; indicators are computed once over all history, with a vectorized pre-filter tested to match the live path day by day | One source of truth for "what would the strategy do", and a 10-year run takes about a second |
| 22 | Next-open fills, slippage on every fill, stop fills at the stop or the gap open, cash never goes negative | Conservative and close to how Alpaca would actually fill the live strategy |
| 23 | Train / validation / out-of-sample as three back-to-back slices, each with fresh cash, always compared with SPY buy-and-hold | Shows whether results hold up outside the period you looked at; there is no parameter optimizer yet, so nothing is tuned on the later slices |
| 24 | Backtests run inside the request and are saved with their exact config and settings | Fast enough not to need a job queue yet; any result can be revisited |
| 25 | AI goes through our own `AIClient` interface using OpenAI Structured Outputs (Responses API, `store=False`) | Answers always arrive as typed fields; tests use a fake and never spend money |
| 26 | The AI's answer schema has no limits; the real `TrendPullbackConfig` validates it, with one retry that feeds back the errors | The AI cannot produce a strategy the rest of the app wouldn't accept; the allowed ranges in the prompt are generated from that same schema |
| 27 | AI drafts are returned, not saved; saving creates a draft strategy marked `source=ai` | A human reviews, backtests and activates every strategy |
| 28 | Daily per-user AI request limit, every call logged with tokens, explanations cached on the decision | Spending stays bounded and visible, and the same question is never paid for twice |
| 29 | News comes from Alpaca's news API through our own `NewsClient`, cached in one shared `news_articles` table keyed by Alpaca's article id | Free with the existing Alpaca key; inserts are idempotent, so the worker can poll often |
| 30 | News never feeds the trading rules | Historical headlines can't be replayed point-in-time reliably, so a news rule could not be backtested honestly |
| 31 | The briefing model only sees facts we gather (account, holdings, decisions, kill switch, headlines with ids); every news note must cite article ids we gave it, or it is dropped | No invented news, and every claim links back to a real headline |
| 32 | One briefing per user per New York day, written by the worker after the close, replaceable on demand; it counts toward the daily AI limit | Predictable cost (about 2 cents a day) and nothing generated twice by accident |
| 33 | Report cards are computed from saved backtest results on read, never stored | Every past run gets a grade, and changing the grading rules regrades everything consistently |
| 34 | Grades cap at C with fewer than 10 trades or when SPY buy-and-hold did better | A grade should never flatter a result that could be luck or that simply holding the market beat |
| 35 | "Is it still working?" compares live paper trades with the newest backtest of the same rules using z-scores (more than 1 below normal = Watch, more than 2 = Off track) and needs at least 5 completed trades | Catches a broken strategy early without crying wolf after two bad trades |
| 36 | Readiness for real money is a checklist, not a gate | Austin's call: users may move to real money whenever they choose; the checklist is guidance |
| 37 | The weekly coach's numbers come from our code; the AI only writes the words and may propose one changed setting, which `StrategyConfig` validates. Unusable ideas are replaced by a fixed next step | The numbers can't be made up, and every suggestion is something the user can actually backtest |
| 38 | The coach may not suggest changing risk per trade or max positions, and its tests run as unsaved rules, not as the strategy's own backtest | No nudging toward bigger bets, and an experiment never becomes the baseline for "Is it still working?" |
| 39 | An hourly job asks "is last Sunday's review still missing?" instead of a Sunday-only job; after any attempt it waits 20 hours | The worker runs on a home computer that may be asleep on Sunday, and a failing request can't repeat every hour |
| 40 | The waitlist lives in our own database with free spam guards (honeypot field, per-address hourly limit, identical reply for new and repeat emails); no email service yet | No subscription while we test demand, and the form can't be used to find out who signed up |
| 41 | Only the owner (first account, or `OWNER_EMAILS`) can list signups | Emails are personal data; other accounts must never see them |
| 42 | Refresh token in an httpOnly SameSite=Strict cookie scoped to `/api/v1/auth`, plus a required custom header on refresh/logout instead of a CSRF token | Page scripts can't steal the long-lived token, and the custom header blocks cross-site requests. It's OWASP's recommended defense for APIs that don't render forms, and it needs no token store |
| 43 | Per-account lockout stored in the database; per-address and unknown-email limits in memory | Lockouts survive restarts. Unknown emails lock the same way as real ones, so the lockout can't reveal who has an account |
| 44 | Security events (sign-ins, failures, lockouts, password changes, token reuse) stored per user and shown in Settings, and deleted with the account | Users can spot someone else trying to get in, and nothing outlives the account |
| 45 | Each user connects their own Alpaca paper account; keys encrypted with Fernet (`BROKER_KEYS_SECRET`), checked with Alpaca before saving, never returned. The `.env` keys serve only the owner. The worker runs every Alpaca job once per connected user | Users never share a balance, positions or kill switch, and market data reaches each user through their own Alpaca keys |

## Known limits (Phase 3)

- Shares are sized from the previous close. If the stock gaps at the open, the fill price differs; the stop is then set from the real fill price.
- Alpaca paper trading does not simulate slippage, fees or market impact, so paper results will look a little better than live would.
- Each user trades in their own Alpaca paper account (decision 45). "Sell everything" on the kill switch sells every position in *that user's* account, including any opened by hand.
- Daily bars and news are cached in shared tables. Each user's own keys fetch their watchlist, but a symbol another user already fetched is read from the cache. Whether that counts as redistribution under Alpaca's data terms is an open question for Alpaca.
- A strategy only sells shares it bought itself; positions you open by hand in Alpaca are never touched (except by "sell everything").

## Known limits (Phase 4)

- Survivorship bias: backtests use today's watchlist, so stocks that were delisted or dropped are missing. The page says so on every result.
- Data comes from Alpaca's free IEX feed. Very old IEX bars can be thin; the result lists any symbol with no history.
- Sizing at the open uses the previous close, the same as live. If the open is higher, the order is trimmed to the cash available.
- The kill switch is ignored in backtests (it is about today, not history); every other risk limit applies.

## Roadmap

1. **Foundation** (done): Compose, FastAPI, PostgreSQL + Alembic, auth, web shell, CI.
2. **Market data and portfolio** (done): Alpaca paper account sync, daily bars cache, indicators, live dashboard.
3. **Strategy engine and risk** (done): built-in swing strategy, risk engine, execution, kill switch, decision log.
4. **Backtesting** (done): costs, slippage, walk-forward splits, metrics vs SPY.
5. **AI** (done): strategy builder with Structured Outputs, trade explanations.
6. **News and briefing** (this phase): Alpaca news, daily AI briefing.

Each phase ships as a pull request with tests and only starts after the previous phase's gate passes.

## Known limits (Phase 6)

- Alpaca's news API is free today but was launched as a beta; Alpaca says it will give notice before any pricing change.
- Headlines and summaries only, no full articles. The briefing can only be as good as those summaries.
- The briefing reads the user's own Alpaca account, like the rest of the app.

## Known limits (weekly coach)

- Trade gains are share price differences only. Positions sold with the kill switch have no recorded sale price, so they are left out of the week's trade numbers.
- The account's weekly change uses Alpaca's daily history, whose time stamps are not documented precisely; the code handles the plausible cases, but it has not been checked against a live account.
- Testing many ideas on the same history will eventually find one that looks good by luck. The out-of-sample period and paper trading are the guard against that.
