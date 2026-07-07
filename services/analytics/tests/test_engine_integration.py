"""Integration tests against a real TimescaleDB.

Run against the Docker Compose stack (`docker compose -f
infra/docker-compose.yml up -d timescaledb redis`, migrations applied).
"""

import uuid
from datetime import UTC, datetime, timedelta

from app.engine import evaluate_sensor
from sqlalchemy import text

from db.session import engine


def unique_sensor_id() -> str:
    return f"test-{uuid.uuid4().hex[:8]}"


def insert_reading(sensor_id: str, sensor_type: str, reading_time: datetime, value: float) -> None:
    with engine.begin() as conn:
        conn.execute(
            text(
                "INSERT INTO readings (sensor_id, sensor_type, reading_time, value, unit) "
                "VALUES (:sid, :st, :rt, :v, 'unit')"
            ),
            {"sid": sensor_id, "st": sensor_type, "rt": reading_time, "v": value},
        )


def cleanup(sensor_id: str) -> None:
    with engine.begin() as conn:
        conn.execute(text("DELETE FROM readings WHERE sensor_id = :sid"), {"sid": sensor_id})
        conn.execute(text("DELETE FROM alerts WHERE sensor_id = :sid"), {"sid": sensor_id})


def test_threshold_breach_raises_alert():
    sensor_id = unique_sensor_id()
    now = datetime.now(UTC)
    try:
        for i in range(5):
            insert_reading(sensor_id, "power", now - timedelta(seconds=5 - i), 500.0 + i)
        insert_reading(sensor_id, "power", now, 5000.0)  # breaches [0, 900]

        with engine.begin() as conn:
            result = evaluate_sensor(conn, sensor_id)

        assert result["is_alerting"] is True
        assert "threshold" in result["new_alerts"]
    finally:
        cleanup(sensor_id)


def test_breach_is_deduplicated_across_cycles():
    sensor_id = unique_sensor_id()
    now = datetime.now(UTC)
    try:
        for i in range(5):
            insert_reading(sensor_id, "power", now - timedelta(seconds=5 - i), 500.0 + i)
        insert_reading(sensor_id, "power", now, 5000.0)

        with engine.begin() as conn:
            first = evaluate_sensor(conn, sensor_id)
        with engine.begin() as conn:
            second = evaluate_sensor(conn, sensor_id)

        assert first["new_alerts"] == ["threshold"]
        assert second["new_alerts"] == []  # already open -- deduped, not re-raised
        assert second["is_alerting"] is True

        with engine.begin() as conn:
            count = conn.execute(
                text("SELECT count(*) FROM alerts WHERE sensor_id = :sid"), {"sid": sensor_id}
            ).scalar()
        assert count == 1
    finally:
        cleanup(sensor_id)


def test_normal_readings_do_not_raise_alert():
    sensor_id = unique_sensor_id()
    now = datetime.now(UTC)
    try:
        for i in range(10):
            insert_reading(sensor_id, "thermal", now - timedelta(seconds=10 - i), 35.0 + (i % 3))

        with engine.begin() as conn:
            result = evaluate_sensor(conn, sensor_id)

        assert result["is_alerting"] is False
        assert result["new_alerts"] == []
    finally:
        cleanup(sensor_id)
