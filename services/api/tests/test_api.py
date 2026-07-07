"""Integration tests against a real TimescaleDB + Redis.

Run against the Docker Compose stack (`docker compose -f
infra/docker-compose.yml up -d timescaledb redis`, migrations applied).
"""

import uuid
from datetime import UTC, datetime, timedelta

from app.main import app
from fastapi.testclient import TestClient
from sqlalchemy import text

from db.cache import redis_client, update_latest
from db.session import engine

client = TestClient(app)


def unique_sensor_id() -> str:
    return f"test-{uuid.uuid4().hex[:8]}"


def cleanup(sensor_id: str) -> None:
    with engine.begin() as conn:
        conn.execute(text("DELETE FROM readings WHERE sensor_id = :sid"), {"sid": sensor_id})
        conn.execute(text("DELETE FROM alerts WHERE sensor_id = :sid"), {"sid": sensor_id})
    redis_client.delete(f"fleet:sensor:{sensor_id}:latest")


def insert_reading(sensor_id: str, sensor_type: str, reading_time: datetime, value: float) -> None:
    with engine.begin() as conn:
        conn.execute(
            text(
                "INSERT INTO readings (sensor_id, sensor_type, reading_time, value, unit) "
                "VALUES (:sensor_id, :sensor_type, :reading_time, :value, 'unit')"
            ),
            {
                "sensor_id": sensor_id,
                "sensor_type": sensor_type,
                "reading_time": reading_time,
                "value": value,
            },
        )


def insert_alert(sensor_id: str, alert_type: str = "threshold") -> int:
    with engine.begin() as conn:
        row = conn.execute(
            text(
                "INSERT INTO alerts "
                "(sensor_id, alert_type, severity, message, metric_value, threshold_value, "
                " status, opened_at) "
                "VALUES (:sid, :alert_type, 'critical', 'test alert', 999, 900, 'open', :now) "
                "RETURNING id"
            ),
            {"sid": sensor_id, "alert_type": alert_type, "now": datetime.now(UTC)},
        ).first()
    return row[0]


def test_sensor_history_returns_readings_in_range():
    sensor_id = unique_sensor_id()
    now = datetime.now(UTC)
    try:
        for i in range(3):
            insert_reading(sensor_id, "thermal", now + timedelta(seconds=i), float(i))

        resp = client.get(f"/api/v1/sensors/{sensor_id}/history", params={"minutes": 60})
        assert resp.status_code == 200
        body = resp.json()
        assert len(body) == 3
        assert [r["value"] for r in body] == [0.0, 1.0, 2.0]
    finally:
        cleanup(sensor_id)


def test_sensor_history_respects_time_window():
    sensor_id = unique_sensor_id()
    now = datetime.now(UTC)
    try:
        insert_reading(sensor_id, "thermal", now - timedelta(hours=2), 111.0)
        insert_reading(sensor_id, "thermal", now, 222.0)

        resp = client.get(f"/api/v1/sensors/{sensor_id}/history", params={"minutes": 60})
        assert resp.status_code == 200
        body = resp.json()
        assert len(body) == 1
        assert body[0]["value"] == 222.0
    finally:
        cleanup(sensor_id)


def test_fleet_reflects_cache_and_alert_status():
    sensor_id = unique_sensor_id()
    try:
        update_latest(sensor_id, "power", datetime.now(UTC).timestamp(), 555.0, "W")
        insert_alert(sensor_id)

        resp = client.get("/api/v1/fleet")
        assert resp.status_code == 200
        body = resp.json()
        assert "health_score" in body

        entry = next(s for s in body["sensors"] if s["sensor_id"] == sensor_id)
        assert entry["value"] == 555.0
        assert entry["is_alerting"] is True
    finally:
        cleanup(sensor_id)


def test_alert_ack_lifecycle():
    sensor_id = unique_sensor_id()
    try:
        alert_id = insert_alert(sensor_id)

        open_ids = [a["id"] for a in client.get("/api/v1/alerts?status=open").json()]
        assert alert_id in open_ids

        resp = client.patch(f"/api/v1/alerts/{alert_id}/ack")
        assert resp.status_code == 200
        assert resp.json()["status"] == "acknowledged"
        assert resp.json()["acknowledged_at"] is not None

        open_ids_after = [a["id"] for a in client.get("/api/v1/alerts?status=open").json()]
        assert alert_id not in open_ids_after

        all_ids = [a["id"] for a in client.get("/api/v1/alerts?status=all").json()]
        assert alert_id in all_ids
    finally:
        cleanup(sensor_id)


def test_ack_nonexistent_alert_returns_404():
    resp = client.patch("/api/v1/alerts/999999999/ack")
    assert resp.status_code == 404
