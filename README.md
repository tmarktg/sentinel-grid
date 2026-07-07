# Sentinel-Grid

An end-to-end sensor-telemetry ingestion & analytics platform for a contested-environment monitoring client.

A national-lab client operates a grid of field sensors (power, thermal, RF, environmental) across a remote facility. A v1 collector already dumps raw readings into a database, but there's no usable fleet view, no anomaly alerting, and no API for downstream consumers. Sentinel-Grid joins that project mid-stream and ships the missing layers: a resilient ingestion service, a documented REST API, an analytics/alerting engine, and an operator dashboard — while treating the existing v1 schema as brownfield (extended via migration, never replaced).

Built solo over 8 weeks / 4 two-week sprints as a portfolio project mapped to a Booz Allen Junior Software Engineer role.

![Sentinel-Grid dashboard, live on AWS: fleet grid with an active RF threshold alert, alerts panel, and a per-sensor drill-down chart](docs/images/live-demo.png)

*Screenshot from a real AWS deployment (EC2 + Docker Compose, see Deployment below) -- fleet grid, an active alert raised by the analytics engine on an injected RF anomaly, and a per-sensor history chart. The deployment has since been torn down (`terraform destroy`) to avoid ongoing cost; `terraform apply` reproduces it on demand.*

## Architecture

```
[telemetry simulator] --HTTP--> [ingestion service] --> [TimescaleDB] <-- [analytics engine]
                                        |                                       |
                                        v                                       v
                                 [Redis: fleet state]  <------------->  [alerts + dedup]
                                        |                                       |         \
                                        +--------------> [FastAPI REST API] <---+          \
                                                                |                       [notifier: C#/.NET]
                                                                v                            |
                                                       [React dashboard]              webhook / log
```

- **Ingestion** accepts telemetry over HTTP, validates it, and writes it idempotently (keyed on `sensor_id` + `timestamp`) so bursty, duplicate, or out-of-order deliveries never corrupt state or drop acknowledged data.
- **TimescaleDB** stores readings as a hypertable for efficient time-range queries and retention management.
- **Analytics** computes rolling-window statistics (mean/variance/z-score) per sensor, flags threshold/anomaly breaches, and rolls up a fleet-health score. Breaches raise deduplicated alerts.
- **API** (FastAPI, OpenAPI-documented) exposes fleet state, per-sensor history, and alert status — the only interface the dashboard is allowed to use.
- **Dashboard** (React) gives operators a fleet grid (status color + text label, never color alone), per-sensor drill-down history charts, and an active-alerts panel with one-click acknowledge, polling the API every 5s.
- **Notifier** (C#/.NET, ASP.NET Core + a hosted `BackgroundService`) polls the same documented API for open alerts, dedups via the same Redis instance, and dispatches new alerts to a webhook (or logs them). A second-language downstream consumer integrating with **zero changes to the Python core** -- see [`docs/adr/0007`](docs/adr/0007-dotnet-notifier-service.md).
- **Observability**: structured JSON logs (`common/logging.py`) across all three backend services (the notifier logs structured JSON too, via ASP.NET Core's own conventions — see ADR 0007), plus Prometheus-format `/metrics` on ingestion (request outcomes, ingest-lag histogram) and API (request counts by route template).

See [`docs/adr/`](docs/adr/) for the reasoning behind key technical decisions, and [`docs/sprint-goals.md`](docs/sprint-goals.md) for the sprint-by-sprint plan.

## Repo layout

```
services/
  ingestion/   FastAPI app: /ingest endpoint(s), validation, TimescaleDB writes
  api/         FastAPI app: fleet state, per-sensor history, alerts
  analytics/   rolling-window stats, anomaly detection, alerting engine
  notifier/    C#/.NET: polls alerts via the API, dedups via Redis, dispatches webhook/log (ADR 0007)
simulator/     synthetic multi-sensor telemetry generator
frontend/      React + Vite dashboard (Dockerfile: dev server; Dockerfile.prod: nginx-served production build)
infra/
  terraform/            AWS IaC -- EC2 + Docker Compose + ECR + SSM (see ADR 0006)
  docker-compose.yml      local dev: builds images locally
  docker-compose.prod.yml deployment: pulls pre-built images from ECR
db/
  models.py, session.py, cache.py   shared SQLAlchemy models/engine + Redis fleet cache (used by all three services)
  migrations/                        Alembic migrations, incl. the inherited v1 schema + its upgrade path
  legacy/v1_writer.py                 simulates the inherited v1 collector, for brownfield-safety testing
common/
  logging.py   shared structured JSON logging, used by all three backend services
.github/workflows/  CI/CD: lint, test, dependency scan, build+push to ECR, deploy
docs/
  adr/              lightweight architecture decision log
  sprint-goals.md    per-sprint goals, written before each sprint starts
  retro.md           end-of-project retro
```

## Local development

```bash
docker compose -f infra/docker-compose.yml up --build
```

That's the whole setup -- a one-shot `migrate` job applies the full Alembic migration history (including converting the inherited v1 `readings` table into a TimescaleDB hypertable, see `docs/adr/0001` and `docs/adr/0003`) and the ingestion/API/analytics services wait on its success before starting, so there's no separate manual migration step. This brings up TimescaleDB, Redis, the ingestion/API/analytics/notifier services, and the frontend dev server locally:
- API: http://localhost:8000 (health check: `/health`, metrics: `/metrics`)
- Ingestion: http://localhost:8001 (health check: `/health`, metrics: `/metrics`)
- Notifier: http://localhost:8002 (health check: `/health`; logs alerts by default, set `WEBHOOK_URL` to actually dispatch them -- see ADR 0007)
- Dashboard: http://localhost:5174
- TimescaleDB: localhost:5433 (user/db `sentinel` / `sentinel_grid` -- published on 5433, not the default 5432, only to dodge a local port conflict; internal container-to-container traffic still uses 5432)
- Redis: localhost:6379

The dashboard's browser-side fetches go directly to the API service (not through the frontend container), so the API allows CORS from the Vite dev server's origin (`CORS_ORIGINS` env var, defaults to `http://localhost:5174,http://localhost:5173`). Override the API base URL the dashboard targets via `frontend/.env` (`VITE_API_BASE_URL`, see `.env.example`).

To re-run migrations manually (e.g. after adding a new one):

```bash
docker compose -f infra/docker-compose.yml exec ingestion alembic -c db/alembic.ini upgrade head
```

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

The notifier's tests (no local .NET SDK needed -- runs via the SDK container, same approach used for anything not installed natively):

```bash
docker run --rm -v $(pwd)/services/notifier:/src -w /src mcr.microsoft.com/dotnet/sdk:8.0 \
  dotnet test Notifier.Tests/Notifier.Tests.csproj
```

## Deployment (AWS)

Terraform in [`infra/terraform/`](infra/terraform/) provisions a single EC2 instance running the same containers via Docker Compose (pulling pre-built images from ECR instead of building locally -- see [`infra/docker-compose.prod.yml`](infra/docker-compose.prod.yml)). See [`docs/adr/0006`](docs/adr/0006-aws-deploy-architecture.md) for why this instead of ECS Fargate+EFS (a known anti-pattern for database workloads) or a managed database (vanilla RDS Postgres doesn't support the `timescaledb` extension).

```bash
cd infra/terraform
terraform init
terraform plan -var="db_password=<a-real-password>"
terraform apply -var="db_password=<a-real-password>"   # provisions real, billable AWS resources
```

Outputs include the dashboard/API URLs, the EC2 instance ID (for `aws ssm start-session --target <id>` shell access -- there's no SSH; see ADR 0006), and the GitHub Actions role ARN to set as the repo's `AWS_ROLE_ARN` secret.

CI/CD (`.github/workflows/ci.yml`) on merge to `main`: lint → test (Python x3 + the .NET notifier) → Trivy dependency scan (required check, covers pip/npm/NuGet) → build & push all 5 images to ECR → deploy via SSM Run Command. Authenticates to AWS via GitHub's OIDC federation (short-lived, repo-scoped tokens) rather than long-lived access keys.

**Verified live** against the real target AWS account -- 23 resources, matching ADR 0006 exactly, then torn down with `terraform destroy` (also 23 resources, clean) to avoid ongoing cost once the screenshot above was captured. `terraform apply` reproduces the same deployment on demand. A few things only surfaced once this was actually deployed, not from reading the code -- each is now fixed in the IaC itself:
- Images must be built `--platform linux/amd64` explicitly -- built natively on an Apple Silicon dev machine, they're arm64 by default and fail to pull on the instance with a cryptic "no matching manifest" error.
- `user_data` only executes on an instance's *original* first boot -- changing it and letting Terraform stop/modify/start the same instance (its normal in-place update path) does **not** re-run it, because cloud-init tracks "already provisioned" per instance-id across the stop/start, not per user_data content. Fixing a user_data bug requires `terraform apply -replace=aws_instance.app` (a real destroy+recreate, new instance-id) -- caught here when `CORS_ORIGINS` came out empty on first boot (the Elastic IP attaches *after* the instance already booted, so its own metadata query for "my public IP" raced and lost). Fixed by not depending on that ordering at all: this single-host demo API has no cookie/session auth, so `CORS_ORIGINS=*` in `templates/user_data.sh.tpl` sidesteps the chicken-and-egg entirely rather than fighting it.
- ECR repositories refuse to be deleted while they still contain images -- `aws_ecr_repository.service` sets `force_delete = true` so `terraform destroy` can actually tear everything down in one pass instead of requiring images to be manually purged first.

## Resilience

Verified by killing the ingestion container mid-simulator-run and restarting it ~12 seconds later: every reading the simulator considered "sent" (147, including a 42-item backlog that queued up during the outage) landed in TimescaleDB exactly once, confirmed by comparing the simulator's own count against `SELECT count(*) FROM readings`. No acknowledged data was lost, and the idempotent upsert ([ADR 0003](docs/adr/0003-dedup-constraint-vs-legacy-writer.md)) meant no duplicates from the retries either. Full log in `docs/sprint-goals.md` Sprint 4.

## Status

All 4 sprints complete: brownfield ingestion, documented API + analytics/alerting engine, React dashboard, and infra/CI/CD hardening with a verified resilience proof. Local stack is a genuine one-command spin-up; the AWS deployment was verified live end-to-end and then torn down to avoid ongoing cost (see Deployment above) -- `terraform apply` reproduces it on demand. See [`docs/sprint-goals.md`](docs/sprint-goals.md) for the sprint-by-sprint detail and [`docs/retro.md`](docs/retro.md) for an honest retro on what went well and what's left.

## Why this maps to the role

This project was built to mirror the day-to-day of a junior engineer joining an existing Booz Allen client team: inheriting a live system, extending it without breaking what's already running, and shipping a complete vertical slice rather than a single-layer demo.

- **Joining an existing architecture, not greenfield fantasy.** Sprint 1 didn't start from a blank schema -- it inherited a deliberately minimal "v1 collector" and its raw table, then migrated it forward (`db/migrations/versions/0001`, `0002`) while proving the original writer still works unmodified. That's the brownfield reality of most client engineering work.
- **Open-source frameworks, taken to production-shaped completion.** FastAPI, SQLAlchemy/Alembic, TimescaleDB, Redis, React, Recharts, ASP.NET Core, Terraform, GitHub Actions -- all mainstream, all wired into a real end-to-end loop (ingest → store → analyze → alert → serve → visualize → notify), not a single-layer proof of concept.
- **Agile, incremental delivery.** Four two-week sprints, each with a written goal doc before it started ([`docs/sprint-goals.md`](docs/sprint-goals.md)) and a demoable increment at the end -- verified against a real running stack every time, not just described.
- **Security hygiene reflecting a cleared-environment posture.** No secrets in code (SSM Parameter Store, gitignored `.tfvars`/`.env`), least-privilege IAM scoped per-resource rather than a shared broad role, no SSH surface (SSM Session Manager instead), OIDC federation instead of long-lived CI credentials, dependency scanning as a required CI check (covering pip, npm, *and* NuGet).
- **Extensibility folded in, not bolted on.** Sensor type is data (a string + config lookup), not a hardcoded branch -- new sensor types or API consumers are meant to slot in without reworking the ingestion/analytics core. Proven concretely, not just claimed: `services/notifier` is a second consumer, in a second language (C#/.NET), integrating purely through the documented API + shared Redis with zero changes to the Python services (ADR 0007) -- exactly the stretch-goal polyglot coverage the role posting calls out.
- **Resilience treated as a real requirement, not a slide.** The out-of-order/duplicate-tolerant ingestion path and the idempotent upsert weren't just designed -- they were verified by actually killing the ingestion container mid-stream and proving zero data loss (see Resilience, above).
