import os
from datetime import UTC, datetime, timedelta

from app.metrics import API_REQUESTS
from app.metrics import render as render_metrics
from app.schemas import AlertOut, FleetOut, ReadingOut, SensorSummary
from fastapi import FastAPI, HTTPException, Query, Request, Response
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import text

from common.logging import configure_logging
from db.cache import get_fleet_health, list_latest
from db.session import SessionLocal

logger = configure_logging("api")

app = FastAPI(title="Sentinel-Grid API", version="1.0.0")

API_PREFIX = "/api/v1"

# The dashboard's browser-side fetches come from the Vite dev server's own
# origin (a different port than this API), so the browser enforces CORS --
# curl/server-to-server calls are unaffected and never hit this.
CORS_ORIGINS = os.environ.get("CORS_ORIGINS", "http://localhost:5174,http://localhost:5173").split(
    ","
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=CORS_ORIGINS,
    allow_methods=["GET", "PATCH"],
    allow_headers=["*"],
)


@app.middleware("http")
async def track_requests(request: Request, call_next):
    response = await call_next(request)
    route = request.scope.get("route")
    path_template = route.path if route else request.url.path
    API_REQUESTS.labels(
        method=request.method, path=path_template, status=response.status_code
    ).inc()
    return response


HISTORY_SQL = text(
    """
    SELECT reading_time, value, unit FROM readings
    WHERE sensor_id = :sensor_id AND reading_time > :since
    ORDER BY reading_time ASC
    LIMIT :limit
    """
)

OPEN_SENSOR_IDS_SQL = text("SELECT DISTINCT sensor_id FROM alerts WHERE status = 'open'")

ALERT_COLUMNS = (
    "id, sensor_id, alert_type, severity, message, "
    "metric_value, threshold_value, status, opened_at, acknowledged_at"
)

ACK_ALERT_SQL = text(
    f"""
    UPDATE alerts SET status = 'acknowledged', acknowledged_at = :now
    WHERE id = :id
    RETURNING {ALERT_COLUMNS}
    """
)


def _alert_from_row(row) -> AlertOut:
    return AlertOut(
        id=row[0],
        sensor_id=row[1],
        alert_type=row[2],
        severity=row[3],
        message=row[4],
        metric_value=row[5],
        threshold_value=row[6],
        status=row[7],
        opened_at=row[8],
        acknowledged_at=row[9],
    )


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.get("/metrics")
def metrics() -> Response:
    body, content_type = render_metrics()
    return Response(body, media_type=content_type)


@app.get(f"{API_PREFIX}/fleet", response_model=FleetOut)
def get_fleet() -> FleetOut:
    latest = list_latest()

    with SessionLocal() as session:
        open_sensor_ids = {row[0] for row in session.execute(OPEN_SENSOR_IDS_SQL).fetchall()}

    sensors = [
        SensorSummary(
            sensor_id=sensor_id,
            sensor_type=data["sensor_type"],
            value=float(data["value"]),
            unit=data.get("unit") or None,
            reading_time=datetime.fromtimestamp(float(data["reading_time"]), tz=UTC),
            is_alerting=sensor_id in open_sensor_ids,
        )
        for sensor_id, data in latest.items()
    ]
    sensors.sort(key=lambda s: s.sensor_id)

    health_score = get_fleet_health()
    if health_score is None:
        # Analytics engine hasn't completed a cycle yet -- compute a live
        # fallback so /fleet is still meaningful immediately after startup.
        total = len(sensors)
        alerting = sum(1 for s in sensors if s.is_alerting)
        health_score = (total - alerting) / total * 100 if total else 100.0

    return FleetOut(sensors=sensors, health_score=health_score)


@app.get(f"{API_PREFIX}/sensors/{{sensor_id}}/history", response_model=list[ReadingOut])
def get_sensor_history(
    sensor_id: str,
    minutes: int = Query(60, ge=1, le=10080),
    limit: int = Query(500, ge=1, le=5000),
) -> list[ReadingOut]:
    since = datetime.now(UTC) - timedelta(minutes=minutes)
    with SessionLocal() as session:
        rows = session.execute(
            HISTORY_SQL, {"sensor_id": sensor_id, "since": since, "limit": limit}
        ).fetchall()

    return [ReadingOut(reading_time=row[0], value=row[1], unit=row[2]) for row in rows]


@app.get(f"{API_PREFIX}/alerts", response_model=list[AlertOut])
def get_alerts(status: str = Query("open", pattern="^(open|acknowledged|all)$")) -> list[AlertOut]:
    query = f"SELECT {ALERT_COLUMNS} FROM alerts"
    params: dict[str, str] = {}
    if status != "all":
        query += " WHERE status = :status"
        params["status"] = status
    query += " ORDER BY opened_at DESC"

    with SessionLocal() as session:
        rows = session.execute(text(query), params).fetchall()

    return [_alert_from_row(row) for row in rows]


@app.patch(f"{API_PREFIX}/alerts/{{alert_id}}/ack", response_model=AlertOut)
def ack_alert(alert_id: int) -> AlertOut:
    with SessionLocal() as session:
        row = session.execute(ACK_ALERT_SQL, {"id": alert_id, "now": datetime.now(UTC)}).fetchone()
        session.commit()

    if row is None:
        raise HTTPException(status_code=404, detail="alert not found")

    logger.info("alert acknowledged", extra={"fields": {"alert_id": alert_id, "sensor_id": row[1]}})
    return _alert_from_row(row)
