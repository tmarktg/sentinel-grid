from sqlalchemy import JSON, Column, DateTime, Float, Integer, String
from sqlalchemy.orm import declarative_base

Base = declarative_base()


class Alert(Base):
    """A threshold or anomaly breach raised by the analytics engine.

    Deduplicated via a partial unique index on (sensor_id, alert_type)
    WHERE status = 'open' (migration 0003) -- only one open alert per
    sensor/condition at a time; acknowledging is terminal, so a fresh
    breach after an ack opens a new alert rather than reopening the old one.
    """

    __tablename__ = "alerts"

    id = Column(Integer, autoincrement=True, primary_key=True)
    sensor_id = Column(String, nullable=False)
    alert_type = Column(String, nullable=False)  # "threshold" | "anomaly"
    severity = Column(String, nullable=False)  # "warning" | "critical"
    message = Column(String, nullable=False)
    metric_value = Column(Float, nullable=False)
    threshold_value = Column(Float, nullable=True)
    status = Column(String, nullable=False, server_default="open")  # "open" | "acknowledged"
    opened_at = Column(DateTime(timezone=True), nullable=False)
    acknowledged_at = Column(DateTime(timezone=True), nullable=True)


class Reading(Base):
    """A single sensor telemetry reading.

    This table originated as the v1 collector's flat `readings` table
    (db/migrations/versions/0001_v1_legacy_readings.py) and was converted to
    a TimescaleDB hypertable in 0002 without changing the columns the
    legacy writer inserts into -- see docs/adr/0003.
    """

    __tablename__ = "readings"

    id = Column(Integer, autoincrement=True, primary_key=True)
    sensor_id = Column(String, nullable=False)
    sensor_type = Column(String, nullable=False)
    reading_time = Column(DateTime(timezone=True), nullable=False, primary_key=True)
    value = Column(Float, nullable=False)
    unit = Column(String, nullable=True)
    raw_payload = Column(JSON, nullable=True)
