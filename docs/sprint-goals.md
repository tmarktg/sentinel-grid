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

## Sprint 4 (Weeks 7-8) — Infra, CI/CD, hardening, resilience proof (complete)
**Goal:** one-command local spin-up, real cloud deploy, security hygiene, resilience demonstration.
- [x] Full one-command Docker Compose stack -- a `migrate` service (one-shot Alembic upgrade) gates ingestion/api/analytics via `service_completed_successfully`, so `docker compose up` alone is enough from a clean slate, no manual migration step
- [x] Frontend production image (`frontend/Dockerfile.prod`, multi-stage Vite build + nginx) for deployment, since the dev server isn't meant for production
- [x] Terraform AWS deploy target (`infra/terraform/`): single EC2 instance + Docker Compose + ECR + SSM-managed secrets, resolving the TimescaleDB-on-RDS limitation flagged in ADR 0001/0002 -- see ADR 0006 for why EC2+EBS over ECS Fargate+EFS (a known anti-pattern for DB workloads) or Timescale Cloud
- [x] Least-privilege IAM throughout: the EC2 instance role can only pull this project's 4 ECR repos, write to its own CloudWatch log group, and read one SSM parameter; GitHub Actions authenticates via OIDC federation (short-lived tokens scoped to this repo) rather than long-lived AWS access keys; no SSH -- instance access is via SSM Session Manager, no open port 22
- [x] Full CI/CD pipeline: lint → test → **Trivy dependency scan** (required check, verified clean against current deps) → build+push all 4 images to ECR → deploy via SSM Run Command, gated to merges on `main`
- [x] Resilience test: killed the ingestion container mid-simulator-run (~12s outage), backlog of 42 queued readings flushed completely on restart -- simulator's own "sent" count (147) matched the database row count (147) exactly, confirming zero acknowledged data lost and no duplicates from the retries
- [x] Final ADR pass (0006), retro notes (`docs/retro.md`), README polish incl. "why this maps to the role"
- **Demo:** `docker compose -f infra/docker-compose.yml up --build` alone brings up a fully migrated, working stack from a clean slate (verified). `terraform apply` was run against the real target AWS account on the project owner's explicit go-ahead (23 resources, matching the plan exactly) -- **the deployment was verified live**: dashboard, API, and ingestion all reachable, seeded with simulator traffic and an injected anomaly, screenshotted (see README). Real deploy-time bugs surfaced and were fixed in the IaC itself (not hand-patched on the instance): images built on Apple Silicon need `--platform linux/amd64` for an x86_64 EC2 instance; `CORS_ORIGINS` computed from instance metadata raced the Elastic IP's attachment (which happens *after* first boot), fixed by not depending on that ordering at all (`CORS_ORIGINS=*`, appropriate since this API has no cookie/session auth) rather than fighting the sequencing; and `user_data` doesn't re-run on a Terraform-driven stop/start (cloud-init tracks "already provisioned" per instance-id), so the fix needed `terraform apply -replace=aws_instance.app`, a real destroy+recreate. The deployment was then torn down on request (`terraform destroy`, 23 resources, clean) to avoid ongoing cost -- which itself surfaced one more real-lifecycle-only bug: ECR refuses to delete a non-empty repository, fixed with `force_delete = true` on `aws_ecr_repository`. No AWS infrastructure is currently running.

## Stretch: C#/.NET Notifier (complete)
**Goal:** the deferred Sprint 0 stretch item ("plus one of Java/C#/.NET if you want stretch coverage") -- a real service, not a hello-world stub, that concretely proves the extensibility claim rather than just asserting it.
- [x] `services/notifier` (ASP.NET Core minimal API + hosted `BackgroundService`): polls `GET /api/v1/alerts?status=open`, dedups via a Redis set, dispatches to a configurable webhook or logs structurally if none is set -- a second-language downstream consumer integrating through the documented public API + shared Redis with **zero changes** to `services/ingestion`, `services/api`, `services/analytics`, `db/`, or `common/`. See ADR 0007.
- [x] 8 xUnit tests (dedup logic, webhook success/failure/log-only-fallback) using in-memory fakes and a fake `HttpMessageHandler` -- no mocking library, no real Redis/HTTP needed for unit tests
- [x] Wired into local dev (`infra/docker-compose.yml`), the AWS deploy (`infra/docker-compose.prod.yml`, `infra/terraform/ecr.tf` + `network.tf`), and CI (`test-notifier` job: `dotnet format` + `dotnet test`; `build-and-push` now builds+pushes a 5th image). The IAM policy in `iam.tf` already iterated `aws_ecr_repository.service` for its resource ARNs, so the 5th repo needed **no IAM code changes** -- a small live confirmation of the extensibility the ADR argues for.
- [x] Trivy dependency scanning now genuinely covers all four ecosystems (pip/npm/NuGet) -- enabled `RestorePackagesWithLockFile` on both .NET projects so their `packages.lock.json` gets scanned too, verified clean.
- **Demo:** verified end-to-end on a clean-slate stack -- baseline simulator traffic, an injected anomaly, the notifier logged the new alert exactly once (dedup confirmed via `SMEMBERS notifier:notified_alert_ids` and across repeated poll cycles), and a real webhook POST to a throwaway local echo server was confirmed dispatched (200 response, logged as "dispatched to webhook"). Along the way, running two notifier instances against the same alert simultaneously (an intentional test-isolation mistake) turned into a free correctness proof: whichever instance notified first won the shared Redis dedup key and the other correctly skipped it -- no double delivery under concurrency, with no coordination code beyond the shared key.
