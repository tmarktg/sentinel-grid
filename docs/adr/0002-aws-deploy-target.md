# ADR 0002: AWS as the cloud deploy target

## Status
Accepted

## Context
The spec calls for IaC (Terraform) targeting "AWS or Azure" for a free-tier cloud deployment, to demonstrate the infra/delivery side of the role rather than just local Docker Compose.

## Decision
Target AWS.

## Rationale
- Deepest free-tier tooling and documentation for the services this project needs (ECS/Fargate or EC2 for containers, RDS for Postgres, IAM for least-privilege access).
- Most directly relevant to defense/national-lab-adjacent engineering contexts, which is the framing of this portfolio project.
- No dependency on Azure-specific tooling the rest of the stack (Docker, Terraform, GitHub Actions) doesn't already assume.

## Consequences
- Terraform (`infra/terraform/`) targets AWS providers exclusively — no multi-cloud abstraction, since that would be premature generalization for a single-deployment portfolio project.
- IAM roles for each service (ingestion, api, analytics) should be scoped to least privilege per the spec's security-hygiene constraint — no shared broad-access role.
- As noted in ADR 0001, TimescaleDB is not a supported extension on vanilla AWS RDS Postgres. Sprint 4 needs to resolve this concretely — likely self-managed Postgres+TimescaleDB on EC2/Fargate rather than RDS, or reassessing at that point if a managed option fits within free-tier constraints. This is an open decision, not a blocker for Sprints 1-3 since local dev runs against Docker Compose regardless.
