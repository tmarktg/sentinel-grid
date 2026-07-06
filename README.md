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
- **Dashboard** (React) gives operators a fleet grid, per-sensor drill-down charts, and an active-alerts panel.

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
db/migrations/ Alembic migrations (includes the inherited v1 schema + its upgrade path)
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
- API: http://localhost:8000 (health check: `/health`)
- Ingestion: http://localhost:8001 (health check: `/health`)
- Frontend: http://localhost:5174
- TimescaleDB: localhost:5432 (user/db `sentinel` / `sentinel_grid`)
- Redis: localhost:6379

Details on running the simulator will land once it's built out in Sprint 1.

## Status

Sprint 0 complete (repo scaffold, local stack skeleton, CI skeleton). Sprint 1 (brownfield ingestion foundation) is next. See [`docs/sprint-goals.md`](docs/sprint-goals.md).
