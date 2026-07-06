# ADR 0001: TimescaleDB over plain partitioned PostgreSQL

## Status
Accepted

## Context
Sentinel-Grid ingests high-frequency, high-volume time-series telemetry from a fleet of sensors. The data layer needs to support efficient time-range queries (per-sensor history, rolling-window analytics), retention/rollup policies as data ages, and reasonable write throughput under bursty load. The spec allows either "PostgreSQL with a time partition, or TimescaleDB."

Plain PostgreSQL with native declarative partitioning (by time range) can satisfy this, but partition management (creating future partitions, dropping/archiving old ones, indexing each partition) is manual work the application or a cron job has to own.

## Decision
Use TimescaleDB, a PostgreSQL extension, rather than hand-rolled partitioning.

## Rationale
- **Hypertables** automate the partitioning TimescaleDB would otherwise require us to script by hand — new time chunks are created transparently.
- **Continuous aggregates** give the analytics engine (Sprint 2) a natural place to materialize rolling-window statistics without recomputing over the full history on every query.
- **Retention policies** are built in, which matters once the fleet has been running long enough that raw high-resolution readings need to be rolled up or dropped.
- It is still Postgres underneath — SQLAlchemy/Alembic, `psycopg`, and standard SQL all work unchanged, so this doesn't add operational complexity beyond loading one extension.
- It's a stronger signal of domain fit for a sensor-telemetry platform than generic partitioning would be.

## Consequences
- Local dev and CI use the `timescale/timescaledb` Docker image instead of plain `postgres`.
- The AWS deploy target (ADR 0002) needs to run TimescaleDB specifically — either self-managed on RDS-compatible compute or via Timescale's own hosted offering — rather than assuming vanilla RDS Postgres supports the extension out of the box. This is a Sprint 4 infra decision to resolve.
- The brownfield migration (Sprint 1) must convert the inherited v1 `readings` table into a hypertable via Alembic without breaking the existing insert shape used by the legacy writer.
