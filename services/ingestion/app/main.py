from datetime import UTC, datetime

from app.metrics import INGEST_LAG_SECONDS, INGEST_READINGS, INGEST_REQUESTS
from app.metrics import render as render_metrics
from app.schemas import ReadingIn
from fastapi import FastAPI, HTTPException, Response
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError

from common.logging import configure_logging
from db.cache import update_latest
from db.session import SessionLocal

logger = configure_logging("ingestion")

app = FastAPI(title="Sentinel-Grid Ingestion Service")

# ON CONFLICT keys off the (sensor_id, reading_time) uniqueness constraint
# added in migration 0002. Re-delivery of the same reading (client retry
# after a dropped ack, simulator resend, etc.) upserts in place instead of
# erroring or duplicating -- required for a lossy field-link environment.
UPSERT_SQL = text(
    """
    INSERT INTO readings (sensor_id, sensor_type, reading_time, value, unit, raw_payload)
    VALUES (:sensor_id, :sensor_type, :reading_time, :value, :unit, :raw_payload)
    ON CONFLICT (sensor_id, reading_time)
    DO UPDATE SET
        sensor_type = EXCLUDED.sensor_type,
        value = EXCLUDED.value,
        unit = EXCLUDED.unit,
        raw_payload = EXCLUDED.raw_payload
    """
)


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.get("/metrics")
def metrics() -> Response:
    body, content_type = render_metrics()
    return Response(body, media_type=content_type)


def _persist_batch(readings: list[ReadingIn]) -> None:
    with SessionLocal() as session:
        for reading in readings:
            session.execute(
                UPSERT_SQL,
                {
                    "sensor_id": reading.sensor_id,
                    "sensor_type": reading.sensor_type,
                    "reading_time": reading.reading_time,
                    "value": reading.value,
                    "unit": reading.unit,
                    "raw_payload": reading.raw_payload,
                },
            )
        session.commit()

    now = datetime.now(UTC)
    for reading in readings:
        reading_time_utc = reading.reading_time
        if reading_time_utc.tzinfo is None:
            reading_time_utc = reading_time_utc.replace(tzinfo=UTC)
        update_latest(
            reading.sensor_id,
            reading.sensor_type,
            reading_time_utc.timestamp(),
            reading.value,
            reading.unit,
        )
        INGEST_LAG_SECONDS.observe(max(0.0, (now - reading_time_utc).total_seconds()))

    INGEST_READINGS.inc(len(readings))


@app.post("/ingest", status_code=202)
def ingest(payload: ReadingIn | list[ReadingIn]) -> dict[str, int]:
    readings = payload if isinstance(payload, list) else [payload]
    if not readings:
        INGEST_REQUESTS.labels(outcome="rejected").inc()
        raise HTTPException(status_code=400, detail="empty batch")

    try:
        _persist_batch(readings)
    except SQLAlchemyError as exc:
        INGEST_REQUESTS.labels(outcome="error").inc()
        logger.exception("ingest failed", extra={"fields": {"reading_count": len(readings)}})
        raise HTTPException(status_code=503, detail="ingestion storage unavailable") from exc

    INGEST_REQUESTS.labels(outcome="accepted").inc()
    logger.info(
        "ingest accepted",
        extra={
            "fields": {
                "reading_count": len(readings),
                "sensor_ids": [r.sensor_id for r in readings],
            }
        },
    )
    return {"accepted": len(readings)}
