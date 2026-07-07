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

## Sprint 2 (Weeks 3-4) — API + analytics core (complete)
**Goal:** documented REST API and a real analytics/alerting engine.
- [x] FastAPI read API: `GET /api/v1/fleet`, `GET /api/v1/sensors/{id}/history`, `GET /api/v1/alerts` (OpenAPI/Swagger at `/docs`, versioned)
- [x] Analytics engine: rolling-window mean/variance/z-score (`services/analytics/app/stats.py`), threshold + z-score anomaly detection, fleet-health scoring published to Redis -- see ADR 0004 for the scheduled-vs-streaming choice
- [x] Alerting: breach-triggered, deduplicated alerts (partial unique index, ADR 0003); `GET /api/v1/alerts` + `PATCH /api/v1/alerts/{id}/ack`
- [x] CI: test job gates on pytest across all three services (real TimescaleDB + Redis via GH Actions `services:`), lint job on Ruff/Black + oxlint
- [x] Refactor: Redis fleet-cache logic (`db/cache.py`) shared between ingestion (writer) and API (reader) instead of duplicated
- [x] **Demo:** live Swagger UI at `/docs`; simulator-driven baseline + an injected extreme reading produced a deduplicated `threshold` alert (confirmed: stayed at exactly 1 row across multiple analytics cycles despite the ongoing breach), visible via `GET /api/v1/alerts`, correctly reflected in `GET /api/v1/fleet`'s `is_alerting` flag, and acknowledgeable via `PATCH /api/v1/alerts/{id}/ack`

## Sprint 3 (Weeks 5-6) — Dashboard (complete)
**Goal:** operator-usable React dashboard, consuming only the documented API.
- [x] Fleet grid view with current state + health/alert status (status color + text label, never color alone)
- [x] Per-sensor drill-down history chart (Recharts, single-series blue line, hairline gridlines, tooltip) -- built per the dataviz skill's form/color/mark guidance
- [x] Active-alerts panel with ack action wired to `PATCH /api/v1/alerts/{id}/ack`
- [x] Structured JSON logging (`common/logging.py`) across all three backend services + `/metrics` (Prometheus exposition format) on ingestion (request outcomes, ingest-lag histogram) and API (request counts by route template, not raw path, to avoid cardinality blowup)
- [x] **Demo:** verified with a real headless-Chromium session (not just curl) -- clean-slate stack, simulator baseline traffic, an injected environmental anomaly appeared in the fleet grid (red status + "Alerting" label) and the alerts panel within one analytics cycle, acknowledging it in the UI cleared it immediately, zero browser console errors, dark mode verified
- Found and fixed during verification: the API needed CORS middleware for the browser (not curl) to reach it cross-origin from the Vite dev server's port -- exactly the kind of bug that only a real browser check catches

## Sprint 4 (Weeks 7-8) — Infra, CI/CD, hardening, resilience proof
**Goal:** one-command local spin-up, real cloud deploy, security hygiene, resilience demonstration.
- Full one-command Docker Compose stack
- Terraform AWS deploy target, least-privilege IAM
- Full CI/CD pipeline (lint → test → build → deploy on merge) with dependency scanning as a required check
- Resilience test: kill ingestion mid-stream, replay out-of-order backlog, prove no acknowledged data lost
- Final ADR pass, retro notes, README polish
- **Demo:** fresh clone → one command → full local stack; live AWS deployment reachable; CI green on a real PR merge
