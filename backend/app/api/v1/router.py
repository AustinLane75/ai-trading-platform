from fastapi import APIRouter

from app.api.v1 import (
    ai,
    auth,
    backtests,
    broker,
    health,
    market,
    news,
    portfolio,
    risk,
    scorecards,
    strategies,
    waitlist,
    watchlists,
)

api_router = APIRouter(prefix="/api/v1")
api_router.include_router(health.router)
api_router.include_router(auth.router)
api_router.include_router(portfolio.router)
api_router.include_router(market.router)
api_router.include_router(watchlists.router)
api_router.include_router(strategies.router)
api_router.include_router(risk.router)
api_router.include_router(backtests.router)
api_router.include_router(ai.router)
api_router.include_router(news.router)
api_router.include_router(scorecards.router)
api_router.include_router(waitlist.router)
api_router.include_router(broker.router)
