from datetime import datetime

from pydantic import BaseModel


class SensorSummary(BaseModel):
    sensor_id: str
    sensor_type: str
    value: float
    unit: str | None
    reading_time: datetime
    is_alerting: bool


class FleetOut(BaseModel):
    sensors: list[SensorSummary]
    health_score: float


class ReadingOut(BaseModel):
    reading_time: datetime
    value: float
    unit: str | None


class AlertOut(BaseModel):
    id: int
    sensor_id: str
    alert_type: str
    severity: str
    message: str
    metric_value: float
    threshold_value: float | None
    status: str
    opened_at: datetime
    acknowledged_at: datetime | None
