from prometheus_client import CONTENT_TYPE_LATEST, Counter, Histogram, generate_latest

INGEST_REQUESTS = Counter(
    "ingest_requests_total", "Ingest HTTP requests handled, by outcome", ["outcome"]
)
INGEST_READINGS = Counter("ingest_readings_total", "Individual readings persisted")
INGEST_LAG_SECONDS = Histogram(
    "ingest_lag_seconds",
    "Delay between a reading's own timestamp and when it was ingested",
    buckets=(0.1, 0.5, 1, 2, 5, 10, 30, 60, 300, 900),
)


def render() -> tuple[bytes, str]:
    return generate_latest(), CONTENT_TYPE_LATEST
