from fastapi import APIRouter
from pydantic import BaseModel
from sqlalchemy import text

from app import __version__
from app.api.deps import DbSession
from app.core.config import get_settings

router = APIRouter(tags=["health"])


class HealthOut(BaseModel):
    status: str
    database: str
    trading_mode: str
    broker: str
    version: str


@router.get("/health", response_model=HealthOut)
def health(db: DbSession) -> HealthOut:
    """Is the API up, can it reach the database, and which trading mode is it in?"""
    try:
        db.execute(text("SELECT 1"))
        database = "ok"
    except Exception:  # any DB failure is reported as "unavailable"
        database = "unavailable"
    return HealthOut(
        status="ok" if database == "ok" else "degraded",
        database=database,
        trading_mode=get_settings().trading_mode,
        broker="configured" if get_settings().alpaca_configured else "not_configured",
        version=__version__,
    )
