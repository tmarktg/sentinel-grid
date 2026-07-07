# Sentinel-Grid: Project Retro

Written at the end of Sprint 4, looking back across all four sprints.

## What went well

- **The brownfield framing held up under actual pressure, not just in theory.** Writing a real "v1 legacy" migration (0001) and a real legacy writer script, then migrating it (0002) while proving the legacy writer still works unmodified, forced honest tradeoffs instead of hand-waved ones -- e.g. ADR 0003's dedup-constraint decision came out of actually confronting "could this migration break the inherited writer" rather than assuming it away.
- **Testing against real infrastructure, not mocks, caught real bugs.** The z-score statistical quirk (a single outlier's own contribution to a small window's stdev caps how large its z-score can be) surfaced first as a live observation during Sprint 2 verification, then again as a failing test assumption in Sprint 4 -- both times because the tests ran against a real TimescaleDB rather than a mocked one. A mocked test would have encoded the wrong assumption and never caught it.
- **Driving the actual UI in a real browser (Sprint 3) caught a bug curl never would have**: the API needed CORS middleware for a browser to reach it cross-origin from the Vite dev server's port. `curl` doesn't enforce CORS, so every "it works" check up to that point was silently wrong for the one client that actually mattered.
- **ADRs pulled their weight.** Six of them, each written at the moment a real tradeoff was made (not retrofitted at the end), turned into a genuinely useful record -- e.g. ADR 0002 explicitly flagged the RDS/TimescaleDB incompatibility as unresolved in Sprint 1, and ADR 0006 resolved it for real in Sprint 4 instead of it being quietly forgotten.

## What was tricky / surprising

- **Two services both wanting the same shape.** ingestion, api, and analytics all use a top-level `app` package, which meant pytest couldn't run them from a single repo-root invocation without Python's module cache colliding across services. Solved with per-service `pytest.ini` files and running each service's tests as its own process -- documented in each ini and in the README so it doesn't look like an oversight later.
- **A single dev machine running several unrelated Docker projects meant real port collisions** (5173 and 5432 both taken by other local projects) that had nothing to do with Sentinel-Grid's own design. Worth remembering when reading the docker-compose files: the 5433/5174 host-port choices are a local-machine accommodation, not a statement about the "right" ports for this project.
- **Fargate + EFS looked like the "more cloud-native" choice for TimescaleDB and would have been the wrong one.** EFS is NFS-backed and not well-suited to Postgres's fsync/file-locking expectations. Choosing the simpler EC2 + EBS path (ADR 0006) instead of the more impressive-looking one was the right call, and only obviously so after actually researching why the "obvious" managed-container path doesn't fit a real database workload.
- **A stray `cd` persisting across shell commands** briefly created an empty nested `frontend/frontend/` directory during Sprint 3. Caught immediately because file writes used absolute paths throughout (so no real content was ever misplaced), but a reminder that relative-path shell state doesn't reset itself between tool calls the way a fresh terminal would.
- **`terraform plan` cannot catch everything -- some bugs only exist at actual deploy time.** Applying for real surfaced three things no amount of `plan`/`validate` would have: images built on Apple Silicon need `--platform linux/amd64` for an x86_64 instance ("no matching manifest" is a confusing error for an architecture mismatch); the AL2023 AMI's snapshot needs a root volume >= 30GB, not the 20GB first configured; and `CORS_ORIGINS` computed from instance metadata at boot raced the Elastic IP's attachment (which Terraform necessarily does *after* the instance exists), landing on an empty value. The last one also taught that changing `user_data` and letting Terraform stop/modify/start the same instance does **not** re-run it -- cloud-init tracks "already provisioned" per instance-id, not per user_data content, so a real fix needed `-replace` (destroy+recreate), not an in-place update.

## What would change with more time

- **Continuous aggregates.** ADR 0004 already flags that the analytics engine's per-cycle raw-row scan would benefit from TimescaleDB continuous aggregates at real scale; not needed at this project's data volume, but the natural next optimization.
- **Multi-instance / real HA for the AWS deploy.** ADR 0006 is explicit that a single EC2 instance is a deliberate single point of failure, appropriate for a portfolio-scale demo, not a claim about how a production multi-tenant system should be architected.
- **A second sensor-type or consumer, to actually exercise the "extensibility" claim.** The schema and analytics thresholds are data-driven rather than hardcoded per type, which should make this cheap -- but it's untested until someone actually adds a fifth sensor type.

## Honest state of things at handoff

- All 22 backend tests green across ingestion/api/analytics; frontend lints clean; every Docker Compose demo in this doc was actually run and verified, not just written and assumed to work.
- `terraform apply` was run against the real target AWS account on the project owner's explicit go-ahead. The deployment is live: dashboard, API, and ingestion all reachable and screenshotted in the README, seeded with simulator traffic and a real alert raised by the analytics engine on an injected anomaly.
- The CI/CD workflow's build/deploy *jobs* are syntactically validated (`actionlint`, `shellcheck`) but the GitHub Actions pipeline itself has never run end-to-end (no GitHub remote/repo secrets configured in this environment) -- the image build/push and SSM deploy steps were exercised manually instead, and behave as designed.
