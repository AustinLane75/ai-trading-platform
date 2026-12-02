# AI Trading Platform

A personal, **paper-trading-only** platform for building, backtesting and running stock and ETF strategies, with AI help to write the strategies and explain the decisions.

> **Paper trading only.** This version cannot place real-money trades. The backend refuses to start unless `TRADING_MODE` is `paper`, and every screen shows a PAPER badge.

The full design (architecture, database, API plan, risk controls and roadmap) is in [docs/architecture.md](docs/architecture.md).

## What works today (Phase 1: foundation)

- FastAPI backend with versioned REST API under `/api/v1` and interactive docs at `/docs`
- PostgreSQL with Alembic migrations
- Account sign-up and sign-in with short-lived access tokens and rotating refresh tokens
- React web app: dark theme, sign-in, the eight main pages (placeholders until their phase), PAPER badge, live API status
- Docker Compose to run everything with one command
- Automated tests and linting for both apps, run on every pull request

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

After your account exists, set `ALLOW_REGISTRATION=false` in `.env` and run `make up` again so nobody else can sign up.

No `make` (for example on Windows)? Use the commands inside the [Makefile](Makefile) directly, such as `docker compose up --build -d`.

### Everyday commands

| Command | What it does |
| --- | --- |
| `make up` / `make down` | Start / stop everything (your data is kept) |
| `make logs` | Follow logs from all services |
| `make test` | Run backend and frontend tests |
| `make lint` | Lint and type-check both apps |
| `make migrate` | Apply database migrations |
| `make psql` | Open a SQL prompt on the database |
| `make reset-db` | Stop everything and **delete** all local data |

## Project layout

```
ai-trading-platform/
├── docker-compose.yml      # db, api, web
├── .env.example            # every setting, no real secrets
├── Makefile                # shortcuts above
├── docs/                   # design and decisions
├── backend/                # Python, FastAPI
│   ├── app/
│   │   ├── main.py         # creates the FastAPI app
│   │   ├── core/           # settings, database, security, logging
│   │   ├── api/v1/         # HTTP endpoints (thin: they call modules)
│   │   └── modules/        # business logic, one folder per module
│   │       └── auth/       # models.py, schemas.py, service.py
│   ├── migrations/         # Alembic database migrations
│   └── tests/
└── web/                    # React, TypeScript, Vite, Tailwind
    └── src/
        ├── api/            # typed API client
        ├── auth/           # sign-in state
        ├── components/     # shared UI pieces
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
