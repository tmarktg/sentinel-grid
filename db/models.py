from sqlalchemy import JSON, Column, DateTime, Float, Integer, String
from sqlalchemy.orm import declarative_base

Base = declarative_base()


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
