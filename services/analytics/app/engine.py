import logging
from datetime import UTC, datetime, timedelta

from app.config import THRESHOLD_BOUNDS, WINDOW_MINUTES, WINDOW_SIZE, Z_SCORE_THRESHOLD
from app.stats import compute_window_stats
from sqlalchemy import text

from db.cache import redis_client
from db.session import engine as db_engine

logger = logging.getLogger("analytics")

SENSORS_SQL = text("SELECT DISTINCT sensor_id FROM readings WHERE reading_time > :since")

WINDOW_SQL = text(
    """
    SELECT sensor_type, value FROM readings
    WHERE sensor_id = :sensor_id AND reading_time > :since
    ORDER BY reading_time DESC
    LIMIT :limit
    """
)

# ON CONFLICT's WHERE clause names the partial unique index (migration
# 0003) as the arbiter -- DO NOTHING is what makes this a no-op, not a
# duplicate alert, for an already-open breach on the same sensor/type.
INSERT_ALERT_SQL = text(
    """
    INSERT INTO alerts
        (sensor_id, alert_type, severity, message,
         metric_value, threshold_value, status, opened_at)
    VALUES
        (:sensor_id, :alert_type, :severity, :message,
         :metric_value, :threshold_value, 'open', :opened_at)
    ON CONFLICT (sensor_id, alert_type) WHERE status = 'open' DO NOTHING
    RETURNING id
    """
)

HAS_OPEN_ALERT_SQL = text("SELECT 1 FROM alerts WHERE sensor_id = :sid AND status = 'open' LIMIT 1")


def _raise_alert(
    conn,
    sensor_id: str,
    alert_type: str,
    severity: str,
    message: str,
    metric_value: float,
    threshold_value: float | None,
) -> bool:
    result = conn.execute(
        INSERT_ALERT_SQL,
        {
            "sensor_id": sensor_id,
            "alert_type": alert_type,
            "severity": severity,
            "message": message,
            "metric_value": metric_value,
            "threshold_value": threshold_value,
            "opened_at": datetime.now(UTC),
        },
    )
    return result.first() is not None


def evaluate_sensor(conn, sensor_id: str) -> dict:
    """Check one sensor's recent window for threshold/anomaly breaches.

    Returns {"is_alerting": bool, "new_alerts": [alert_type, ...]} -- the
    former feeds the fleet-health rollup, the latter is just for logging.
    """
    since = datetime.now(UTC) - timedelta(minutes=WINDOW_MINUTES)
    rows = conn.execute(
        WINDOW_SQL, {"sensor_id": sensor_id, "since": since, "limit": WINDOW_SIZE}
    ).fetchall()
    if not rows:
        return {"is_alerting": False, "new_alerts": []}

    sensor_type = rows[0][0]
    values = [row[1] for row in reversed(rows)]  # oldest -> newest
    latest = values[-1]
    new_alerts = []

    bounds = THRESHOLD_BOUNDS.get(sensor_type)
    if bounds:
        low, high = bounds
        if latest < low or latest > high:
            breached_bound = high if latest > high else low
            if _raise_alert(
                conn,
                sensor_id,
                "threshold",
                "critical",
                f"{sensor_type} reading {latest:.2f} is outside bounds [{low}, {high}]",
                latest,
                breached_bound,
            ):
                new_alerts.append("threshold")

    stats = compute_window_stats(values)
    if stats and stats.z_score is not None and abs(stats.z_score) >= Z_SCORE_THRESHOLD:
        if _raise_alert(
            conn,
            sensor_id,
            "anomaly",
            "warning",
            f"{sensor_type} reading {latest:.2f} is a statistical outlier "
            f"(z-score {stats.z_score:.2f} over last {len(values)} readings)",
            latest,
            Z_SCORE_THRESHOLD,
        ):
            new_alerts.append("anomaly")

    is_alerting = conn.execute(HAS_OPEN_ALERT_SQL, {"sid": sensor_id}).first() is not None
    return {"is_alerting": is_alerting, "new_alerts": new_alerts}


def run_cycle() -> None:
    since = datetime.now(UTC) - timedelta(minutes=WINDOW_MINUTES)
    with db_engine.begin() as conn:
        sensor_ids = [row[0] for row in conn.execute(SENSORS_SQL, {"since": since}).fetchall()]

        alerting_count = 0
        for sensor_id in sensor_ids:
            result = evaluate_sensor(conn, sensor_id)
            if result["is_alerting"]:
                alerting_count += 1
            for alert_type in result["new_alerts"]:
                logger.info(
                    "alert raised",
                    extra={"fields": {"sensor_id": sensor_id, "alert_type": alert_type}},
                )

    total = len(sensor_ids)
    healthy = total - alerting_count
    health_score = (healthy / total * 100) if total else 100.0
    redis_client.set("fleet:health", health_score)
    logger.info(
        "cycle complete",
        extra={
            "fields": {
                "sensors_evaluated": total,
                "sensors_alerting": alerting_count,
                "health_score": health_score,
            }
        },
    )
