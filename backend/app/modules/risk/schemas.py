from pydantic import BaseModel, ConfigDict, Field


class RiskSettingsIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    max_position_pct: float = Field(ge=1, le=25, description="Largest single position, % of equity")
    max_exposure_pct: float = Field(
        ge=10, le=100, description="Total invested, % of equity. 100 means no margin."
    )
    max_daily_loss_pct: float = Field(
        ge=0.5, le=10, description="Stop new buys for the day after losing this % of equity"
    )
    max_open_positions: int = Field(ge=1, le=50)


class RiskSettingsOut(RiskSettingsIn):
    trading_enabled: bool


class KillSwitchIn(BaseModel):
    engaged: bool
    close_positions: bool = Field(False, description="Also sell every open position now")


class KillSwitchResult(BaseModel):
    trading_enabled: bool
    orders_cancelled: int
    positions_closed: int
