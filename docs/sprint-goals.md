# Sprint Goals

One page per sprint, written before the sprint starts. Stands in for product-owner sign-off.

## Sprint 0 — Setup (complete)
**Goal:** repo scaffold, local stack skeleton, and CI skeleton in place so Sprint 1 coding can start immediately.
- [x] Repo directory structure
- [x] Git initialized
- [x] README with architecture diagram
- [x] Docker Compose skeleton: TimescaleDB + Redis + service stubs (verified end-to-end: all health checks pass)
- [x] GitHub Actions skeleton: lint job green (Ruff/Black for Python, oxlint for frontend)
- [x] First ADRs (TimescaleDB choice, AWS choice)

## Sprint 1 (Weeks 1-2) — Brownfield ingestion foundation (complete)
**Goal:** inherited v1 collector + resilient ingestion service writing real data end-to-end.
- [x] Minimal "v1 schema" (raw `readings` table) + trivial legacy insert script (the brownfield artifact) -- `db/migrations/versions/0001_v1_legacy_readings.py`, `db/legacy/v1_writer.py`
- [x] Alembic migration to a TimescaleDB hypertable that doesn't break the v1 writer's insert shape -- `db/migrations/versions/0002_hypertable_and_dedup.py` (see ADR 0003 for the dedup-constraint tradeoff)
- [x] Ingestion FastAPI service: `POST /ingest` (single + batch), validation, idempotent upsert, tolerant of out-of-order/duplicate delivery
- [x] Telemetry simulator v1: multi-sensor synthetic data, configurable rate/burstiness/dropout (`simulator/simulate.py`)
- [x] Redis cache: latest-reading-per-sensor, atomic check-and-set so out-of-order delivery can't regress it
- [x] pytest coverage on validation + idempotency edge cases (10 tests, all green)
- [x] **Demo:** verified end-to-end from a clean-slate stack (`docker compose down -v` then rebuild) -- migrations applied inside the ingestion container, legacy writer still works unmodified against the migrated hypertable, simulator run with injected dropouts/bursts landed all readings via retry, Redis fleet cache populated per sensor

## Sprint 2 (Weeks 3-4) — API + analytics core
**Goal:** documented REST API and a real analytics/alerting engine.
- FastAPI read API: `GET /fleet`, `GET /sensors/{id}/history`, `GET /alerts` (OpenAPI/Swagger, versioned `/api/v1`)
- Analytics engine: rolling-window mean/variance/z-score, threshold + z-score anomaly detection, fleet-health scoring
- Alerting: breach-triggered, deduplicated alerts; `GET /alerts` + `PATCH /alerts/{id}/ack`
- CI: test job gates on pytest, lint job on Ruff/Black
- **Demo:** live Swagger UI; simulated anomaly produces a deduplicated alert visible via API

## Sprint 3 (Weeks 5-6) — Dashboard
**Goal:** operator-usable React dashboard, consuming only the documented API.
- Fleet grid/map view with current state + health/alert status
- Per-sensor drill-down history chart (Recharts)
- Active-alerts panel with ack action
- Structured logging + basic `/metrics` endpoint
- **Demo:** live dashboard, inject anomaly via simulator, watch alert appear and get acked in the UI

## Sprint 4 (Weeks 7-8) — Infra, CI/CD, hardening, resilience proof
**Goal:** one-command local spin-up, real cloud deploy, security hygiene, resilience demonstration.
- Full one-command Docker Compose stack
- Terraform AWS deploy target, least-privilege IAM
- Full CI/CD pipeline (lint → test → build → deploy on merge) with dependency scanning as a required check
- Resilience test: kill ingestion mid-stream, replay out-of-order backlog, prove no acknowledged data lost
- Final ADR pass, retro notes, README polish
- **Demo:** fresh clone → one command → full local stack; live AWS deployment reachable; CI green on a real PR merge
