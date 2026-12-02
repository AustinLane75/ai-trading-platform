import uuid

from sqlalchemy.orm import Session

from app.modules.audit.service import record
from app.modules.risk.engine import RiskLimits
from app.modules.risk.models import RiskSettings
from app.modules.risk.schemas import RiskSettingsIn, RiskSettingsOut


def get_settings_row(db: Session, user_id: uuid.UUID) -> RiskSettings:
    """The user's limits, created with the agreed defaults on first use."""
    row = db.get(RiskSettings, user_id)
    if row is None:
        row = RiskSettings(
            user_id=user_id,
            max_position_pct=10,
            max_exposure_pct=100,
            max_daily_loss_pct=3,
            max_open_positions=10,
            trading_enabled=True,
        )
        db.add(row)
        db.commit()
    return row


def to_out(row: RiskSettings) -> RiskSettingsOut:
    return RiskSettingsOut(
        max_position_pct=float(row.max_position_pct),
        max_exposure_pct=float(row.max_exposure_pct),
        max_daily_loss_pct=float(row.max_daily_loss_pct),
        max_open_positions=row.max_open_positions,
        trading_enabled=row.trading_enabled,
    )


def to_limits(row: RiskSettings) -> RiskLimits:
    out = to_out(row)
    return RiskLimits(**out.model_dump())


def update(db: Session, user_id: uuid.UUID, values: RiskSettingsIn) -> RiskSettings:
    row = get_settings_row(db, user_id)
    before = to_out(row).model_dump()
    for key, value in values.model_dump().items():
        setattr(row, key, value)
    record(db, user_id, "risk.updated", {"before": before, "after": values.model_dump()})
    db.commit()
    return row
