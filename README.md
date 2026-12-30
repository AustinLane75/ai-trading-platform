# LaneX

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
- Connection to your Alpaca paper account
- Dashboard: equity, today's and overall P&L, equity chart, open positions, recent orders, market open/closed
- Portfolio and Trade History pages
- Market Scanner: a watchlist (20 liquid ETFs and large caps to start) with daily RSI, MACD and 200-day trend, and a price chart with 50/200-day averages
- Daily price bars cached in PostgreSQL; a background worker refreshes them at 4:30 PM New York time on weekdays

**Phase 3: strategies and risk engine (paper trades)**
- One built-in swing strategy, **Trend pullback**: buy a pullback in an uptrend (price and 50-day above 200-day, RSI dips under 40, MACD turning up); sell on RSI above 70, a close below the 50-day, or after 20 trading days. Every number is editable, and each edit is saved as a new version.
- Strategies start as **drafts** and never trade until you press **Activate**. Pause stops new buys; open positions keep their stops and exit rules.
- **Risk engine** checks every buy against hard limits you set on the Settings page: largest position (10%), total invested (100%, no margin), daily loss limit (3%), open positions (10), plus market hours, tradable symbol and no duplicate positions. Strategies and AI cannot change these limits.
- **Kill switch** on the Settings page: blocks all new buys at once; optionally sells everything in the paper account.
- **Stop-loss** on every position: a GTC stop order at Alpaca, entry minus 2 × ATR, placed as soon as the entry fills.
- **Decision log**: every signal with its reasons, and every risk rejection with the rule that blocked it.
- **Preview signals**: a dry run of a strategy on today's bars, placing nothing.
- Worker schedule (New York time, weekdays): 4:30 PM download bars and check strategies; every 5 minutes while the market is open, send approved orders and track fills.

**Phase 4: backtesting**
- Backtesting page: replay any strategy over past prices (back to 2016) with your watchlist and your risk limits
- Same rule code and same risk engine as live trading. Signals on the close, fills at the next open, slippage (5 bps default) and optional commission on every fill, stop-losses filled at the stop or at the open on a gap
- Results for the whole period and for three back-to-back slices (train 60%, validation 20%, out-of-sample 20%), each compared with buying and holding SPY: return, yearly return, max drawdown, Sharpe, trades, win rate, profit factor, time invested
- Account value chart against SPY, every trade with why it sold, and which risk rules blocked buys
- Downloads older daily prices from Alpaca on first use (free plan); every run is saved with the exact rules and settings used
- Tested for no look-ahead: future prices can't change past results, and the fast backtest path gives the same answer as live evaluation on every day

**Phase 5: AI strategy builder (OpenAI, paid per request)**
- Strategy Builder page: describe how you want to trade in plain English; the AI drafts Trend pullback settings, says why it chose each change, and lists anything you asked for that the template can't do (short selling, options, leverage...)
- The AI only proposes. Its settings are checked by the same rules as a hand-made strategy (out-of-range answers are sent back once, then rejected), saved only when you click Save, and saved as a draft that never trades until you backtest and activate it
- "Explain" on any decision in the log: a plain-English explanation of what the strategy saw and, for blocked orders, which risk limit stopped it and why. Saved, so each explanation is paid for once
- Cost guards: a daily request limit per user (50 by default), every request logged with its token counts, and `OPENAI_API_KEY` optional (the rest of the app works without it)
- Model is one setting: `OPENAI_MODEL` (default `gpt-6.2-sol`)

**Phase 6: News and daily briefing (news is free with Alpaca)**
- Headlines for your watchlist and holdings from Alpaca's news API, included with the free market data plan. Fetched every 30 minutes on weekdays from 7 AM to 6 PM ET, and on demand
- Daily AI briefing on the Dashboard, written at 4:30 PM ET after the close: the account, the strategies' decisions (including anything the risk engine blocked) and the news that matters for your symbols, each news note linked to its source headlines. "Rewrite" makes a fresh one (one AI request, about 2 cents)
- Headlines for the selected symbol on the Market Scanner
- News is for reading only. It never feeds the trading rules, because old headlines can't be replayed reliably in a backtest

**Report card, "Is it still working?" and readiness**
- Every backtest gets an A to F report card from five checks: beat buying and holding SPY, held up on the period it never saw, worst drop no deeper than the market's, smooth enough for its return, and enough trades to trust. Too few trades, or losing to SPY, caps the grade at C
- "Is it still working?" compares each strategy's paper trades with its backtest (average trade, win rate, how often it trades) and flags Watch or Off track when results fall well outside what the backtest says is normal. The daily briefing mentions any strategy that needs attention
- "Ready for real money?" is an optional checklist (grade C or better, 30 days and 20 trades on paper, results matching the backtest). It is a guide, never a gate

**Weekly AI coach**
- A review on the Dashboard every Sunday at 5 PM ET: what your strategies did that week, one lesson, and one idea to test. "Review last 7 days" writes one on demand. If the computer was off on Sunday, it is written the next time the worker runs
- The week's numbers (your account vs SPY, trades, gain or loss, blocked orders) are worked out by the code, not the AI
- The idea is always one changed setting on one strategy, checked by the same rules as a hand-made strategy. "Test it in Backtesting" opens it ready to run. The coach never places trades, changes a strategy, or suggests bigger bets
- Cost: one AI request per review, about 1 to 3 cents, so roughly 5 to 15 cents a month

**Public front page and waitlist**
- Signed-out visitors to `/` (or anyone at `/welcome`) see a front page explaining the product, with an email signup for the waitlist. No paid email service: signups are stored in our own database.
- Spam guards that cost nothing: a hidden field bots fill in, 5 signups per hour per address, and the same reply whether or not an email was already on the list (so the form can't reveal who signed up).
- The site owner sees the signups, what each person is interested in, and a CSV download at the bottom of Settings. The owner is the first account created, or the emails in `OWNER_EMAILS`.
- Nothing is emailed yet. To contact people, download the CSV. Sending launch emails would need an email service, and we'll check with you before adding one.

**Launch polish**
- Privacy policy and terms pages (plain-English drafts; have them reviewed before launch), linked from a footer with the copyright year. Set `CONTACT_EMAIL` in `.env` to show a contact address.
- A real 404 page, a title for every page, a search description, a link-preview image (`og-image.png`) and a favicon set (SVG, ICO, Apple touch icon, app icons). `robots.txt` lets search engines see only the public pages.
- A getting-started checklist on the Dashboard for new users: connect Alpaca, build a strategy, backtest it, switch it on. It ticks itself off and can be hidden.
- Works on phones: a menu button replaces the top navigation on small screens, every page fits a 390 px wide screen without sideways scrolling, and the front page has a pinned signup button.

**Interface**
- Plain-English labels, a one-line description on each section, and an (i) next to every trading term (RSI, moving averages, momentum, ATR, P&L, buying power, drawdown, Sharpe...) that explains it on hover, keyboard focus or tap
- Brokerage-style layout: top menu, an account bar on every page (equity, day P&L, buying power, cash, market hours), dense tables with aligned monospace numbers
- Follows your computer's light or dark setting, with a switch in the top bar to force either one
- IBM Plex Sans and Mono fonts and Lucide icons, both free and bundled with the app (no external requests)

| Light | Dark |
| --- | --- |
| ![Dashboard, light theme](docs/screenshots/dashboard-light.png) | ![Scanner, dark theme](docs/screenshots/scanner-dark.png) |
| ![Strategies, light theme](docs/screenshots/strategies-light.png) | ![Settings, dark theme](docs/screenshots/settings-dark.png) |
| ![AI Strategy Builder, light theme](docs/screenshots/builder-light.png) | ![Backtesting, dark theme](docs/screenshots/backtest-dark.png) |
| ![Dashboard with briefing and headlines, light theme](docs/screenshots/briefing-light.png) | ![Backtest report card, dark theme](docs/screenshots/report-card-dark.png) |
| ![Sign in, light theme](docs/screenshots/signin-lanex.png) | ![Sign in, dark theme](docs/screenshots/signin-lanex-dark.png) |
| ![Front page, light theme](docs/screenshots/landing-light.png) | ![Front page, dark theme](docs/screenshots/landing-dark.png) |
| ![Strategy track record, light theme](docs/screenshots/track-record-light.png) | ![Weekly coach, light theme](docs/screenshots/coach-light.png) |

_Screenshots use simulated test data (the backtest runs on random-walk prices, so its numbers mean nothing)._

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

Every user trades in their own Alpaca paper account, so nobody shares a balance, positions or a kill switch.

1. Create an account at [alpaca.markets](https://alpaca.markets) and open the **Paper Trading** dashboard (it starts with $100k of simulated money).
2. Generate an API key and secret there.
3. In the app, open **Settings** and paste them into **Alpaca practice account**. LaneX checks them with Alpaca and stores them encrypted.
4. Open **Market Scanner** and click **Sync prices** to download daily prices for your watchlist.

As the site owner you can instead put your keys in `.env` as `ALPACA_API_KEY` and `ALPACA_SECRET_KEY`; they're used only for your account. In production, set `BROKER_KEYS_SECRET` (see `.env.example`).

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
│   │       ├── ai/         # OpenAI client, strategy drafts, explanations, usage log
│   │       ├── audit/      # append-only log of important actions
│   │       ├── backtest/   # replay strategies over history, metrics, saved runs
│   │       ├── broker/     # Alpaca paper account
│   │       ├── engine/     # strategy rules as pure functions (shared with backtests)
│   │       ├── execution/  # decisions, orders, fills, stop-losses
│   │       ├── market_data/# daily bars cache and indicators
│   │       ├── risk/       # hard limits and the kill switch
│   │       ├── strategies/ # strategy configs, versions, status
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
- Sign-in uses two tokens. The short-lived access token (15 minutes) is kept only in the page's memory. The refresh token (7 days) is an httpOnly, SameSite=Strict cookie that scripts can't read. It's marked Secure (HTTPS only) in production. Nothing sensitive goes in `localStorage`.
- CSRF: the two endpoints that use the cookie (refresh and sign-out) also require an `X-CSRF-Protection` header. Other sites can't add that header without our permission, and our CORS settings refuse it.
- Sign-in protection: 5 wrong passwords lock an account for 15 minutes. Emails with no account behave the same way, so the lockout can't reveal who has signed up. Each network address also gets 30 sign-in attempts per 15 minutes and 10 sign-ups per hour.
- Sign-up gives the same answer whether or not an email is taken. Full protection here needs email verification, which comes with an email service.
- Change password (Settings) signs out every other device. Delete account removes everything we store about you. Your Alpaca paper account isn't touched.
- Settings shows recent sign-in activity: sign-ins, wrong passwords, lockouts and password changes, with the device and network address.
- Requests over 1 MB are refused. Every response carries browser hardening headers. In production the API also sends HSTS and a strict content policy, and hides `/docs`.
- Headlines sent to the AI are cleaned of hidden characters and length-capped. The AI is told that news text is untrusted. Whatever it writes is checked against a fixed format, and it can never place trades.
- Rate limits are kept in memory. That's fine for one server, but they would need to move to shared storage if we ever ran several.
