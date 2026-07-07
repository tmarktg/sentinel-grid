# ADR 0007: C#/.NET alert notifier for polyglot stretch coverage

## Status
Accepted

## Context
`Project.docx`'s stack-discipline constraint mentions "plus one of Java/C#/.NET if you want stretch coverage." Sprint 0 explicitly deferred this to keep the core 8-week plan realistic (see `docs/sprint-goals.md`). With the core project (Sprints 0-4) complete and verified live on AWS, this adds that stretch -- but a hello-world stub in a second language wouldn't actually demonstrate anything the spec cares about. The real claim to prove is the extensibility one: "new sensor types and new API consumers should slot in without reworking the core."

## Decision
A C#/.NET service (`services/notifier`, ASP.NET Core minimal API + a hosted `BackgroundService`) that polls `GET /api/v1/alerts?status=open`, dedups notifications via a Redis set, and dispatches new alerts to a configurable webhook (or logs them if none is configured).

## Rationale
- **A downstream consumer proves extensibility; a reimplementation doesn't.** A second language re-implementing ingestion or the API would just be duplicated effort. A notifier that only talks to the documented `/api/v1` contract and the existing shared Redis -- with zero changes to `services/ingestion`, `services/api`, `services/analytics`, `db/`, or `common/` -- is a direct, checkable demonstration of the spec's own extensibility claim.
- **A real use case, not a toy.** Alert-on-webhook is genuinely what an ops team integrating with a monitoring platform would want next (Slack/PagerDuty/email relay), not a contrived stretch-goal exercise.
- **Matches the existing observability convention.** Exposing its own `/health` (ASP.NET Core minimal API) keeps it consistent with the three Python services rather than being an unobservable headless process.
- **Shares infra rather than duplicating it.** Redis is already running for the Python services; the notifier's dedup set (`notifier:notified_alert_ids`) is just another consumer of that same instance, not a new dependency.

## Consequences
- **Redis dedup-set growth is unbounded.** Alert ids are never removed from the set. Acceptable at this project's scale and lifetime; a production version would add a TTL sweep or bound the set by opened_at age. Documented here rather than silently ignored.
- **Per-language logging conventions differ.** The Python services emit a custom JSON schema (`common/logging.py`: `timestamp`/`level`/`service`/`message`); the notifier uses ASP.NET Core's built-in JSON console formatter, which has its own schema (`Category`/`LogLevel`/`State`, etc.). Both are structured JSON to stdout, satisfying the spec's observability requirement, but they are not byte-identical across the language boundary. This is a deliberate, honest choice over hand-rolling a matching formatter in C# to force artificial parity -- real polyglot systems normalize divergent per-service log shapes downstream (e.g. in CloudWatch/ELK), they don't force every language to emit identical bytes.
- **Idempotent under concurrent instances by construction.** Verified directly during implementation: with two notifier instances (a persistent one and an ad-hoc test one) polling the same API and Redis simultaneously, whichever instance notifies an alert first marks it in the shared Redis set and the other correctly skips it -- no double-delivery, no coordination needed beyond the shared dedup key.
- **Webhook delivery failures never silently drop an alert.** `WebhookNotifier` only reports success when the POST actually succeeds; a failed delivery leaves the alert unmarked in Redis so the next poll cycle retries it -- the same "never silently drop" resilience philosophy as the rest of this project (see ADR 0003's ingestion idempotency), applied in a second language.
