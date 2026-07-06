"""Integration tests against a real TimescaleDB + Redis.

Run these against the Docker Compose stack (`docker compose -f
infra/docker-compose.yml up -d timescaledb redis`, migrations applied) --
they exercise the actual ON CONFLICT upsert and the Redis Lua script, which
a mocked DB/cache would not meaningfully cover.
"""

import uuid
from datetime import UTC, datetime, timedelta

from app.cache import get_latest
from app.main import app
from fastapi.testclient import TestClient
from sqlalchemy import text

from db.session import engine

client = TestClient(app)


def unique_sensor_id() -> str:
    return f"test-{uuid.uuid4().hex[:8]}"


def cleanup(sensor_id: str) -> None:
    with engine.begin() as conn:
        conn.execute(text("DELETE FROM readings WHERE sensor_id = :sid"), {"sid": sensor_id})


def test_single_ingest_persists_row():
    sensor_id = unique_sensor_id()
    reading_time = datetime.now(UTC).isoformat()
    try:
        resp = client.post(
            "/ingest",
            json={
                "sensor_id": sensor_id,
                "sensor_type": "thermal",
                "reading_time": reading_time,
                "value": 21.5,
                "unit": "C",
            },
        )
        assert resp.status_code == 202
        assert resp.json() == {"accepted": 1}

        with engine.begin() as conn:
            rows = conn.execute(
                text("SELECT value FROM readings WHERE sensor_id = :sid"), {"sid": sensor_id}
            ).fetchall()
        assert len(rows) == 1
        assert rows[0][0] == 21.5
    finally:
        cleanup(sensor_id)


def test_batch_ingest_persists_all_rows():
    sensor_id = unique_sensor_id()
    now = datetime.now(UTC)
    payload = [
        {
            "sensor_id": sensor_id,
            "sensor_type": "power",
            "reading_time": (now + timedelta(seconds=i)).isoformat(),
            "value": float(i),
        }
        for i in range(3)
    ]
    try:
        resp = client.post("/ingest", json=payload)
        assert resp.status_code == 202
        assert resp.json() == {"accepted": 3}

        with engine.begin() as conn:
            count = conn.execute(
                text("SELECT count(*) FROM readings WHERE sensor_id = :sid"), {"sid": sensor_id}
            ).scalar()
        assert count == 3
    finally:
        cleanup(sensor_id)


def test_duplicate_reading_upserts_not_duplicates():
    sensor_id = unique_sensor_id()
    reading_time = datetime.now(UTC).isoformat()
    try:
        client.post(
            "/ingest",
            json={
                "sensor_id": sensor_id,
                "sensor_type": "thermal",
                "reading_time": reading_time,
                "value": 10.0,
            },
        )
        resp = client.post(
            "/ingest",
            json={
                "sensor_id": sensor_id,
                "sensor_type": "thermal",
                "reading_time": reading_time,
                "value": 99.0,
            },
        )
        assert resp.status_code == 202

        with engine.begin() as conn:
            rows = conn.execute(
                text("SELECT value FROM readings WHERE sensor_id = :sid"), {"sid": sensor_id}
            ).fetchall()
        assert len(rows) == 1
        assert rows[0][0] == 99.0
    finally:
        cleanup(sensor_id)


def test_out_of_order_reading_does_not_regress_cache():
    sensor_id = unique_sensor_id()
    now = datetime.now(UTC)
    newer = now.isoformat()
    older = (now - timedelta(hours=1)).isoformat()
    try:
        client.post(
            "/ingest",
            json={
                "sensor_id": sensor_id,
                "sensor_type": "thermal",
                "reading_time": newer,
                "value": 50.0,
            },
        )
        client.post(
            "/ingest",
            json={
                "sensor_id": sensor_id,
                "sensor_type": "thermal",
                "reading_time": older,
                "value": 999.0,
            },
        )

        cached = get_latest(sensor_id)
        assert cached is not None
        assert float(cached["value"]) == 50.0
    finally:
        cleanup(sensor_id)


def test_same_timestamp_upsert_refreshes_cache():
    sensor_id = unique_sensor_id()
    reading_time = datetime.now(UTC).isoformat()
    try:
        client.post(
            "/ingest",
            json={
                "sensor_id": sensor_id,
                "sensor_type": "thermal",
                "reading_time": reading_time,
                "value": 1.0,
            },
        )
        client.post(
            "/ingest",
            json={
                "sensor_id": sensor_id,
                "sensor_type": "thermal",
                "reading_time": reading_time,
                "value": 2.0,
            },
        )

        cached = get_latest(sensor_id)
        assert cached is not None
        assert float(cached["value"]) == 2.0
    finally:
        cleanup(sensor_id)
