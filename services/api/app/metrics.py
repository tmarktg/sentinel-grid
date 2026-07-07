from prometheus_client import CONTENT_TYPE_LATEST, Counter, generate_latest

# Labeled by the route's path *template* (e.g. "/api/v1/sensors/{sensor_id}/history"),
# never the raw resolved path -- otherwise one label series per sensor_id would
# make this metric's cardinality grow with the fleet instead of staying fixed.
API_REQUESTS = Counter("api_requests_total", "API requests handled", ["method", "path", "status"])


def render() -> tuple[bytes, str]:
    return generate_latest(), CONTENT_TYPE_LATEST
