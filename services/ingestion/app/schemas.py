from datetime import datetime
from typing import Any

from pydantic import BaseModel, Field


class ReadingIn(BaseModel):
    sensor_id: str = Field(min_length=1)
    sensor_type: str = Field(min_length=1)
    reading_time: datetime
    value: float
    unit: str | None = None
    raw_payload: dict[str, Any] | None = None
