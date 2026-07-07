# ADR 0004: Scheduled polling analytics engine, not streaming-on-ingest

## Status
Accepted

## Context
The analytics engine needs to compute rolling-window statistics (mean/variance/z-score) per sensor and raise threshold/anomaly alerts. There are two natural places to do this:

1. **Streaming-on-ingest**: compute stats and check thresholds inline, inside the ingestion service, every time a reading is written.
2. **Scheduled polling**: a separate `analytics` service/process that periodically queries TimescaleDB for each sensor's recent window, computes stats, and raises alerts independently of the write path.

## Decision
Scheduled polling, running as its own process (`services/analytics`), on a fixed interval (`ANALYTICS_INTERVAL_SECONDS`, default 15s).

## Rationale
- **Write-path latency and coupling.** Ingestion's job is to accept and durably persist telemetry from unreliable field links as fast and simply as possible (see ADR 0001-0003). Bolting anomaly detection onto every write couples two concerns with very different failure/scaling profiles: a slow or buggy analytics computation should never be able to slow down or fail an ingest request.
- **Rolling windows want a batch of rows, not one.** Streaming-on-ingest would still have to re-query the last N readings per sensor to compute a rolling mean/stdev anyway (there's no meaningful "streaming" update for z-score without maintaining running-sum state per sensor in memory, which reintroduces a whole other class of state-management problems for a small analytics job). A periodic query does the same computation more simply and is trivially horizontally scalable (each sensor's window query is independent).
- **Matches the existing architecture.** `services/analytics` already exists as its own container in the Sprint 0 scaffold and `docs/sprint-goals.md`/the project spec describe it as a distinct engine ("Rolling-window statistics... threshold + simple anomaly detection... derived fleet-health scoring"), not as ingestion middleware.
- **Bounded alert latency is fine here.** A 15-second detection lag for a monitoring dashboard (not a safety-critical control loop) is an acceptable tradeoff for the simplicity gained.

## Consequences
- Alerts and the fleet-health score can lag ingestion by up to `ANALYTICS_INTERVAL_SECONDS`. This is fine for an operator dashboard; it would not be for closed-loop control, which is out of scope for Sentinel-Grid.
- The analytics engine polls `SELECT DISTINCT sensor_id FROM readings WHERE reading_time > now() - window` each cycle rather than subscribing to a stream, which is simple but re-scans recent data every cycle. At the data volumes in this project (a portfolio-scale sensor fleet) this is not a performance concern; a future iteration facing real scale could move to TimescaleDB continuous aggregates (already flagged as a benefit of TimescaleDB in ADR 0001) to avoid the repeated raw-row scan.
- Alert dedup (`docs/adr/0003`) matters more under this model than it would under streaming: since the same open condition gets re-evaluated every cycle, the partial unique index on `(sensor_id, alert_type)` is what prevents the analytics loop from creating a new alert every 15 seconds for the same ongoing breach.
