# ADR 0003: Adding a (sensor_id, reading_time) uniqueness constraint during the brownfield migration

## Status
Accepted

## Context
The spec's brownfield constraint says: "you may extend [the v1 schema], but you must not break existing writers -- migrations only, no rip-and-replace." Migration 0002 (see `docs/adr/0001`) converts the inherited `readings` table to a TimescaleDB hypertable and, in the same migration, adds a unique constraint on `(sensor_id, reading_time)` so the new ingestion service can use `ON CONFLICT ... DO UPDATE` for idempotent upserts.

Adding a uniqueness constraint to an existing table is exactly the kind of change that *could* break an existing writer -- if the legacy collector ever inserted two rows with the same `(sensor_id, reading_time)`, it would now get a constraint violation instead of two rows.

## Decision
Add the constraint anyway, in the same migration as the hypertable conversion.

## Rationale
- The legacy writer (`db/legacy/v1_writer.py`, simulating the inherited v1 collector) never referenced a de-dup key -- it just inserts whatever it's given, with the DB's autoincrement `id` as the only implicit uniqueness. It has no retry logic and doesn't resend prior sensor readings, so it never intentionally produces two rows for the same `(sensor_id, reading_time)`. Verified empirically: it runs unmodified against the migrated schema (Sprint 1 demo).
- A hypothetical double-send from the legacy path (e.g. a network hiccup causing an app-level retry) hitting the constraint is a very different failure mode than the ingestion service's deliberate retries: the legacy writer was never resilient to lossy links in the first place (that's the entire reason Sentinel-Grid exists), so this ADR doesn't consider "the legacy writer becomes resilient to retries" an existing behavior that needs preserving.
- The alternative -- not adding the constraint yet, and instead having the ingestion service manage idempotency purely in application code (e.g. read-then-write) -- trades a real correctness guarantee (atomic upsert) for a purely hypothetical legacy edge case, and reintroduces race conditions under concurrent ingestion requests.

## Consequences
- If the legacy collector is ever found in practice to send duplicate `(sensor_id, reading_time)` pairs, that write would fail post-migration. This is a known, accepted limitation, not an oversight -- flagging it here so a future maintainer doesn't have to rediscover the tradeoff.
- The ingestion service's `ON CONFLICT DO UPDATE` (see `services/ingestion/app/main.py`) is what actually exercises this constraint for idempotent retries; it wouldn't be possible to add later without a similar backward-compatibility judgment call, so it was better to make the call once, deliberately, up front.
