# Sentinel-Grid

An end-to-end sensor-telemetry ingestion & analytics platform for a contested-environment monitoring client.

A national-lab client operates a grid of field sensors (power, thermal, RF, environmental) across a remote facility. A v1 collector already dumps raw readings into a database, but there's no usable fleet view, no anomaly alerting, and no API for downstream consumers. Sentinel-Grid joins that project mid-stream and ships the missing layers: a resilient ingestion service, a documented REST API, an analytics/alerting engine, and an operator dashboard — while treating the existing v1 schema as brownfield (extended via migration, never replaced).

Built solo over 8 weeks / 4 two-week sprints as a portfolio project mapped to a Booz Allen Junior Software Engineer role.

## Architecture

```
[telemetry simulator] --HTTP--> [ingestion service] --> [TimescaleDB] <-- [analytics engine]
                                        |                                       |
                                        v                                       v
                                 [Redis: fleet state]                  [alerts + dedup]
                                        |                                       |
                                        +--------------> [FastAPI REST API] <---+
                                                                |
                                                                v
                                                       [React dashboard]
```

- **Ingestion** accepts telemetry over HTTP, validates it, and writes it idempotently (keyed on `sensor_id` + `timestamp`) so bursty, duplicate, or out-of-order deliveries never corrupt state or drop acknowledged data.
- **TimescaleDB** stores readings as a hypertable for efficient time-range queries and retention management.
- **Analytics** computes rolling-window statistics (mean/variance/z-score) per sensor, flags threshold/anomaly breaches, and rolls up a fleet-health score. Breaches raise deduplicated alerts.
- **API** (FastAPI, OpenAPI-documented) exposes fleet state, per-sensor history, and alert status — the only interface the dashboard is allowed to use.
- **Dashboard** (React) gives operators a fleet grid (status color + text label, never color alone), per-sensor drill-down history charts, and an active-alerts panel with one-click acknowledge, polling the API every 5s.
- **Observability**: structured JSON logs (`common/logging.py`) across all three backend services, plus Prometheus-format `/metrics` on ingestion (request outcomes, ingest-lag histogram) and API (request counts by route template).

See [`docs/adr/`](docs/adr/) for the reasoning behind key technical decisions, and [`docs/sprint-goals.md`](docs/sprint-goals.md) for the sprint-by-sprint plan.

## Repo layout

```
services/
  ingestion/   FastAPI app: /ingest endpoint(s), validation, TimescaleDB writes
  api/         FastAPI app: fleet state, per-sensor history, alerts
  analytics/   rolling-window stats, anomaly detection, alerting engine
simulator/     synthetic multi-sensor telemetry generator
frontend/      React + Vite dashboard
infra/
  terraform/   AWS IaC
  docker-compose.yml
db/
  models.py, session.py, cache.py   shared SQLAlchemy models/engine + Redis fleet cache (used by all three services)
  migrations/                        Alembic migrations, incl. the inherited v1 schema + its upgrade path
  legacy/v1_writer.py                 simulates the inherited v1 collector, for brownfield-safety testing
common/
  logging.py   shared structured JSON logging, used by all three backend services
.github/workflows/  CI/CD
docs/
  adr/              lightweight architecture decision log
  sprint-goals.md    per-sprint goals, written before each sprint starts
```

## Local development

```bash
docker compose -f infra/docker-compose.yml up --build
```

Brings up TimescaleDB, Redis, the ingestion/API/analytics services, and the frontend dev server locally:
- API: http://localhost:8000 (health check: `/health`, metrics: `/metrics`)
- Ingestion: http://localhost:8001 (health check: `/health`, metrics: `/metrics`)
- Dashboard: http://localhost:5174
- TimescaleDB: localhost:5432 (user/db `sentinel` / `sentinel_grid`)
- Redis: localhost:6379

The dashboard's browser-side fetches go directly to the API service (not through the frontend container), so the API allows CORS from the Vite dev server's origin (`CORS_ORIGINS` env var, defaults to `http://localhost:5174,http://localhost:5173`). Override the API base URL the dashboard targets via `frontend/.env` (`VITE_API_BASE_URL`, see `.env.example`).

### Running migrations

```bash
docker compose -f infra/docker-compose.yml exec ingestion alembic -c db/alembic.ini upgrade head
```

Applies the full migration history, including converting the inherited v1 `readings` table into a TimescaleDB hypertable (see `docs/adr/0001` and `docs/adr/0003`).

### Legacy writer (brownfield proof)

```bash
docker compose -f infra/docker-compose.yml exec ingestion python -m db.legacy.v1_writer
```

Simulates the inherited v1 collector's raw INSERTs, to demonstrate the migration didn't break it.

### Telemetry simulator

From the host, against a Python virtualenv with `simulator/requirements.txt` installed:

```bash
python simulator/simulate.py --sensors 10 --interval 2 --dropout-probability 0.1 --burst-probability 0.05
```

Emits synthetic multi-sensor readings to the ingestion service's `POST /ingest`, with configurable rate, burstiness, and simulated dropout/retry. Run `--help` for all options.

### API docs

Swagger/OpenAPI UI: http://localhost:8000/docs. Routes are versioned under `/api/v1`:
- `GET /api/v1/fleet` — current state of every sensor (from the Redis cache) plus a fleet-health score
- `GET /api/v1/sensors/{sensor_id}/history?minutes=60&limit=500` — raw readings from TimescaleDB
- `GET /api/v1/alerts?status=open|acknowledged|all` — alerts (defaults to open)
- `PATCH /api/v1/alerts/{alert_id}/ack` — acknowledge an alert

### Tests

Each service's top-level package is named `app`, so tests run **per service**, not from the repo root (running them together would collide in Python's module cache — see the comment in each `pytest.ini`):

```bash
pip install -r services/ingestion/requirements-dev.txt \
            -r services/api/requirements-dev.txt \
            -r services/analytics/requirements-dev.txt

(cd services/ingestion && pytest)
(cd services/api && pytest)
(cd services/analytics && pytest)
```

Validation and pure-stats tests run standalone; the integration tests (idempotent upsert, out-of-order cache handling, alert dedup, ack lifecycle) need TimescaleDB + Redis running and migrated (`docker compose -f infra/docker-compose.yml up -d timescaledb redis` + the migration command above). This is also exactly what CI runs (`.github/workflows/ci.yml`).

## Status

Sprint 3 complete (React dashboard: fleet grid, per-sensor drill-down charts, active-alerts panel with ack; structured logging + `/metrics` across the backend). Sprint 4 (infra, CI/CD hardening, resilience proof) is next. See [`docs/sprint-goals.md`](docs/sprint-goals.md).
