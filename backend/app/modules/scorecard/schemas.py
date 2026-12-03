import uuid
from datetime import date
from typing import Literal

from pydantic import BaseModel

Mark = Literal["pass", "partial", "fail"]
Grade = Literal["A", "B", "C", "D", "F"]
HealthStatus = Literal["on_track", "watch", "off_track", "too_early", "no_baseline", "not_running"]


class GradeCheck(BaseModel):
    key: str
    label: str
    mark: Mark
    points: int
    max_points: int
    detail: str


class ReportCard(BaseModel):
    grade: Grade
    score: int
    summary: str
    checks: list[GradeCheck]


class HealthCheck(BaseModel):
    label: str
    live: str
    expected: str
    status: Literal["ok", "watch", "off"]


class Health(BaseModel):
    status: HealthStatus
    headline: str
    checks: list[HealthCheck]
    live_trades: int
    running_since: date | None
    baseline_id: uuid.UUID | None
    baseline_name: str | None
    baseline_same_rules: bool


class ReadinessItem(BaseModel):
    label: str
    done: bool
    detail: str


class Readiness(BaseModel):
    done: int
    total: int
    items: list[ReadinessItem]


class Scorecard(BaseModel):
    strategy_id: uuid.UUID
    strategy_name: str
    strategy_status: str
    report_card: ReportCard | None
    health: Health
    readiness: Readiness
