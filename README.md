# AI Trading Platform

A personal, **paper-trading-only** platform for building, backtesting and running stock and ETF strategies, with AI help to write the strategies and explain the decisions.

> **Paper trading only.** This version cannot place real-money trades. The backend refuses to start unless `TRADING_MODE` is `paper`, and every screen shows a PAPER badge.

The full design (architecture, database, API plan, risk controls and roadmap) is in [docs/architecture.md](docs/architecture.md).

## What works today

**Phase 1: foundation**
- FastAPI backend with versioned REST API under `/api/v1` and interactive docs at `/docs`
- PostgreSQL with Alembic migrations
- Account sign-up and sign-in with short-lived access tokens and rotating refresh tokens
- React web app: dark theme, sign-in, the eight main pages, PAPER badge, live API status
- Docker Compose to run everything with one command
- Automated tests and linting for both apps, run on every pull request

**Phase 2: market data and portfolio**
- Read-only connection to your Alpaca paper account (it cannot place orders yet)
- Dashboard: equity, today's and overall P&L, equity chart, open positions, recent orders, market open/closed
- Portfolio and Trade History pages
- Market Scanner: a watchlist (20 liquid ETFs and large caps to start) with daily RSI, MACD and 200-day trend, and a price chart with 50/200-day averages
- Daily price bars cached in PostgreSQL; a background worker refreshes them at 4:30 PM New York time on weekdays

**Interface**
- Brokerage-style layout: top menu, an account bar on every page (equity, day P&L, buying power, cash, market hours), dense tables with aligned monospace numbers
- Follows your computer's light or dark setting, with a switch in the top bar to force either one
- IBM Plex Sans and Mono fonts and Lucide icons, both free and bundled with the app (no external requests)

| Light | Dark |
| --- | --- |
| ![Dashboard, light theme](docs/screenshots/dashboard-light.png) | ![Scanner, dark theme](docs/screenshots/scanner-dark.png) |

_Screenshots use simulated test data._

## Run it locally

You need [Docker Desktop](https://www.docker.com/products/docker-desktop/) and Git. Nothing in Phase 1 needs a paid service or an API key.

```bash
git clone https://github.com/AustinLane75/ai-trading-platform.git
cd ai-trading-platform
make setup   # creates .env with a random secret (or: python3 scripts/make_env.py)
make up      # builds and starts the database, API and web app
```

Then open:

- Web app: http://localhost:5173 (click **Create one** to make your account)
- API docs: http://localhost:8000/docs

### Connect Alpaca paper trading (free)

1. Create an account at [alpaca.markets](https://alpaca.markets) and open the **Paper Trading** dashboard (it starts with $100k of simulated money).
2. Generate an API key and secret there.
3. Put them in your `.env` as `ALPACA_API_KEY` and `ALPACA_SECRET_KEY`, then run `make up` again.
4. In the app, open **Market Scanner** and click **Sync prices** to download daily prices for your watchlist.

The app only ever uses Alpaca's paper endpoint and the free IEX data feed. Paper fills are simulated: they ignore slippage, fees and market impact, so treat paper results as optimistic.

After your account exists, set `ALLOW_REGISTRATION=false` in `.env` and run `make up` again so nobody else can sign up.

No `make` (for example on Windows)? Use the commands inside the [Makefile](Makefile) directly, such as `docker compose up --build -d`.

### Everyday commands

| Command | What it does |
| --- | --- |
| `make up` / `make down` | Start / stop everything (your data is kept). Run `make up` after pulling new code. |
| `make logs` | Follow logs from all services |
| `make test` | Run backend and frontend tests |
| `make lint` | Lint and type-check both apps |
| `make migrate` | Apply database migrations |
| `make psql` | Open a SQL prompt on the database |
| `make reset-db` | Stop everything and **delete** all local data |

## Project layout

```
ai-trading-platform/
├── docker-compose.yml      # db, api, worker, web
├── .env.example            # every setting, no real secrets
├── Makefile                # shortcuts above
├── docs/                   # design and decisions
├── backend/                # Python, FastAPI
│   ├── app/
│   │   ├── main.py         # creates the FastAPI app
│   │   ├── worker.py       # scheduled jobs (python -m app.worker)
│   │   ├── core/           # settings, database, security, logging
│   │   ├── api/v1/         # HTTP endpoints (thin: they call modules)
│   │   └── modules/        # business logic, one folder per module
│   │       ├── auth/       # users and sign-in
│   │       ├── broker/     # Alpaca paper account (read-only for now)
│   │       ├── market_data/# daily bars cache and indicators
│   │       └── watchlists/ # symbols each user follows
│   ├── migrations/         # Alembic database migrations
│   └── tests/
└── web/                    # React, TypeScript, Vite, Tailwind
    └── src/
        ├── api/            # typed API client
        ├── auth/           # sign-in state
        ├── components/     # shared UI pieces and charts
        ├── layouts/        # app shell with sidebar
        └── routes/         # pages and navigation
```

Each backend module follows the same pattern: `models.py` (database tables), `schemas.py` (request and response shapes), `service.py` (the logic). Endpoints in `api/v1` stay thin and call the service.

## Working without Docker (optional)

Useful for running tests from VS Code. You need Python 3.12+, Node 22 and a PostgreSQL 16 database (the Compose `db` service works: `docker compose up -d db`).

```bash
# Backend
cd backend
python3 -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"
cp ../.env .env                 # the API reads settings from here
alembic upgrade head
uvicorn app.main:app --reload   # http://localhost:8000/docs
pytest                          # needs the trading_test database from Compose

# Frontend (another terminal)
cd web
npm install
npm run dev                     # http://localhost:5173
npm test
```

## Security notes

- Secrets live only in `.env`, which git ignores. Never commit it.
- Passwords are hashed with Argon2. Refresh tokens are stored only as hashes, work once, and reusing an old one signs out every session.
- The browser keeps the refresh token in `localStorage` so you stay signed in. Before any public launch this moves to an httpOnly cookie.
