from fastapi import APIRouter

from app.api.deps import CurrentUser, DbSession, OptionalBroker
from app.modules.execution import service as execution
from app.modules.risk import service
from app.modules.risk.schemas import KillSwitchIn, KillSwitchResult, RiskSettingsIn, RiskSettingsOut

router = APIRouter(tags=["risk"])


@router.get("/risk/settings", response_model=RiskSettingsOut)
def get_settings(user: CurrentUser, db: DbSession) -> RiskSettingsOut:
    return service.to_out(service.get_settings_row(db, user.id))


@router.put("/risk/settings", response_model=RiskSettingsOut)
def update_settings(body: RiskSettingsIn, user: CurrentUser, db: DbSession) -> RiskSettingsOut:
    return service.to_out(service.update(db, user.id, body))


@router.post("/risk/kill-switch", response_model=KillSwitchResult)
def kill_switch(
    body: KillSwitchIn, user: CurrentUser, db: DbSession, broker: OptionalBroker
) -> KillSwitchResult:
    cancelled, closed = execution.set_kill_switch(
        db, broker, user.id, body.engaged, body.close_positions
    )
    return KillSwitchResult(
        trading_enabled=not body.engaged, orders_cancelled=cancelled, positions_closed=closed
    )
