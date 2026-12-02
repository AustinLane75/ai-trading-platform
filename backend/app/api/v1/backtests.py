import uuid

from fastapi import APIRouter, HTTPException, status

from app.api.deps import CurrentUser, DbSession, OptionalMarketData
from app.modules.backtest import service
from app.modules.backtest.schemas import BacktestOut, BacktestRequest, BacktestSummary
from app.modules.strategies import service as strategies

router = APIRouter(tags=["backtests"])


@router.post("/backtests", response_model=BacktestOut, status_code=status.HTTP_201_CREATED)
def run_backtest(
    body: BacktestRequest, user: CurrentUser, db: DbSession, market_data: OptionalMarketData
) -> BacktestOut:
    """Replay a strategy over history. Downloads older prices first if needed."""
    try:
        row = service.run(db, market_data, user.id, body)
    except strategies.NotFoundError:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Strategy not found") from None
    except service.NoDataError as exc:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, str(exc)) from None
    return service.to_out(row)


@router.get("/backtests", response_model=list[BacktestSummary])
def list_backtests(user: CurrentUser, db: DbSession) -> list[BacktestSummary]:
    return [service.to_summary(r) for r in service.list_for_user(db, user.id)]


@router.get("/backtests/{run_id}", response_model=BacktestOut)
def get_backtest(run_id: uuid.UUID, user: CurrentUser, db: DbSession) -> BacktestOut:
    try:
        return service.to_out(service.get_for_user(db, user.id, run_id))
    except service.NotFoundError:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Backtest not found") from None


@router.delete("/backtests/{run_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_backtest(run_id: uuid.UUID, user: CurrentUser, db: DbSession) -> None:
    try:
        service.delete(db, user.id, run_id)
    except service.NotFoundError:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Backtest not found") from None
