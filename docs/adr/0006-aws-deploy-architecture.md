# ADR 0006: Single EC2 instance running Docker Compose, not ECS Fargate

## Status
Accepted

## Context
ADR 0002 flagged an open question: vanilla AWS RDS for PostgreSQL does not support installing the `timescaledb` extension, so the managed-database path assumed by "RDS for Postgres" doesn't actually work for this project. Sprint 4 has to resolve this concretely with a real Terraform deploy target.

Three realistic options for running actual TimescaleDB on AWS:
1. **ECS Fargate + EFS** for the stateful TimescaleDB container (Fargate tasks have no local persistent disk, so persistent storage means EFS).
2. **Self-managed EC2 + EBS**, running the same Docker Compose stack (or close to it) as local dev, with a normal block-storage volume for the Postgres data directory.
3. **Timescale Cloud** (Timescale Inc.'s own managed service) instead of AWS-hosted Postgres.

## Decision
Option 2: a single EC2 instance (free-tier eligible `t3.micro`/`t2.micro`), running the same containers via Docker Compose, with an EBS-backed data directory for TimescaleDB.

## Rationale
- **EFS is a known anti-pattern for database workloads.** EFS is a network filesystem (NFS-based); Postgres's data directory relies on POSIX file-locking and low-latency fsync behavior that NFS-backed storage does not reliably provide at the consistency/latency Postgres expects. This is a well-documented footgun, not a hypothetical -- encoding it into this project's IaC would be knowingly shipping a fragile design to look more "cloud-native," which is worse than a simpler design that's actually correct.
- **Timescale Cloud contradicts ADR 0002.** ADR 0002 chose AWS specifically; introducing a second managed vendor (with its own account, API key, and billing) to work around a self-imposed AWS constraint undermines the reason AWS was chosen in the first place.
- **EC2 + EBS mirrors local dev almost exactly.** The same `docker-compose.yml` shape (adjusted to pull pre-built images instead of building locally -- see `infra/docker-compose.prod.yml`) runs on the instance, so there's very little "it works differently in prod" surface area, which is exactly the kind of environment parity a small team benefits from.
- **Simplicity is the right call at this scale.** A single sensor-telemetry portfolio deployment doesn't need ECS's scheduling, service discovery, or rolling-deploy machinery. One instance, one Elastic IP, one Compose file is honest about the actual scale of this project, and is easier to reason about, secure, and tear down.

## Architecture
- **Network**: the account's default VPC/subnets (no NAT gateway, no custom routing -- keeps this free-tier-friendly and simple).
- **Compute**: one EC2 instance with an attached Elastic IP (stable address across stop/start), running Docker + the Compose plugin via a `user_data` bootstrap script.
- **Images**: built and pushed to 4 ECR repositories (ingestion, api, analytics, frontend) by CI on merge to `main` (see the CI/CD workflow); the instance pulls `:latest` on deploy.
- **Secrets**: the TimescaleDB password lives in SSM Parameter Store as a `SecureString`, fetched by the instance at boot via `aws ssm get-parameter` (instance role scoped to that one parameter ARN) and written to a `.env` file consumed by Compose -- never committed, never baked into an image.
- **IAM**: the instance's role is scoped to exactly four things -- pull from this project's 4 ECR repos, write to this project's CloudWatch Logs group, read that one SSM parameter, and the managed `AmazonSSMManagedInstanceCore` policy for Session Manager. No broader EC2/S3/etc. access.
- **Access**: no SSH. Shell access (when needed) is via AWS Systems Manager Session Manager, not an open port 22 -- no key pair to generate/rotate/leak, no inbound SSH rule to restrict by CIDR, and every session is logged in CloudTrail. The security group has **no inbound SSH rule at all**.
- **Security group**: inbound 80 (frontend), 8000 (API), 8001 (ingestion) from the internet. No inbound on 5432/6379/22 -- TimescaleDB and Redis are only reachable from other containers on the instance's private Docker network, and there's no SSH surface to expose in the first place.

## Consequences
- This is a single point of failure by design -- acceptable for a portfolio deployment demonstrating the IaC/deploy skill, not a claim that this is how a real production multi-tenant system should be architected at scale. A future iteration facing real uptime/scale requirements would revisit this (e.g., RDS-compatible managed Postgres once/if AWS supports the extension, or a proper multi-AZ container orchestration setup).
- Deploys are "pull new images, recreate containers" (via SSM Run Command from CI, not open SSH from GitHub Actions -- keeps the security group's SSH access limited to the operator's own IP, not CI's ephemeral runners).
- `terraform apply` against this configuration provisions real, billable AWS resources. It was deliberately not run as part of writing this ADR or the accompanying Terraform -- `terraform validate`/`plan` only, pending explicit go-ahead.
