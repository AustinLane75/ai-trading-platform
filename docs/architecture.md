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
| 9 | Alpaca client hard-coded to `paper=True`; no order-placing method until Phase 3 | Phase 2 cannot trade, even by mistake |
| 10 | Daily bars, split- and dividend-adjusted, re-downloaded for a 2-year window on each sync | Adjusted history changes after corporate actions; a full window keeps the cache correct and fits the free plan's limits |
| 11 | Indicators are pure functions that only look backwards (tested) | The same code will run in backtests without look-ahead bias |
| 12 | Equity chart comes from Alpaca's portfolio history endpoint | Accurate from day one, no snapshot job needed yet |

## Roadmap

1. **Foundation** (done): Compose, FastAPI, PostgreSQL + Alembic, auth, web shell, CI.
2. **Market data and portfolio** (this phase): Alpaca paper account sync, daily bars cache, indicators, live dashboard.
3. **Strategy engine and risk**: built-in swing strategy, risk engine, execution, kill switch, decision log.
4. **Backtesting**: costs, slippage, walk-forward splits, metrics vs SPY.
5. **AI**: strategy builder with Structured Outputs, trade explanations, then news and briefing.

Each phase ships as a pull request with tests and only starts after the previous phase's gate passes.
