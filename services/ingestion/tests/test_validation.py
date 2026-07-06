from app.main import app
from fastapi.testclient import TestClient

client = TestClient(app)


def test_missing_required_field_rejected():
    resp = client.post("/ingest", json={"sensor_id": "s1"})
    assert resp.status_code == 422


def test_wrong_value_type_rejected():
    resp = client.post(
        "/ingest",
        json={
            "sensor_id": "s1",
            "sensor_type": "thermal",
            "reading_time": "2026-01-01T00:00:00Z",
            "value": "not-a-number",
        },
    )
    assert resp.status_code == 422


def test_empty_sensor_id_rejected():
    resp = client.post(
        "/ingest",
        json={
            "sensor_id": "",
            "sensor_type": "thermal",
            "reading_time": "2026-01-01T00:00:00Z",
            "value": 1.0,
        },
    )
    assert resp.status_code == 422


def test_missing_reading_time_rejected():
    resp = client.post(
        "/ingest",
        json={"sensor_id": "s1", "sensor_type": "thermal", "value": 1.0},
    )
    assert resp.status_code == 422


def test_empty_batch_rejected():
    resp = client.post("/ingest", json=[])
    assert resp.status_code == 400
