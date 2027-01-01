# Project status

Last documentation baseline: 2026-12-30. This document describes the supplied `Sentinel-main-updated.zip` snapshot and the test results reported by the project owner after that snapshot was prepared.

## Implemented

### Backend foundation

- FastAPI application and health endpoints: `/`, `/health`, `/health/db`, `/health/redis`.
- Settings loaded from the repository-root `.env` via `pydantic-settings`.
- SQLAlchemy database engine/session using PostgreSQL + psycopg.
- Alembic migration chain; supplied snapshot head is `1ad18b3efb9d`.
- User registration/login, Argon2 password hashing, JWT access tokens, hashed refresh-token storage, refresh rotation, revocation, and current-user dependency.
- Repository metadata CRUD, filtering, and per-user ownership scoping.
- Scan record creation/list/detail/cancel API and Celery enqueue integration.
- Celery app configured with Redis broker/backend, JSON serialization, UTC, late acknowledgements, prefetch multiplier 1, and task time limits.
- Finding model, Pydantic schemas, service layer, and authenticated list/detail APIs with owner scoping, filters, and pagination.

### Frontend

- React + TypeScript + Vite application shell.
- Dark application layout with header/sidebar.
- Dashboard page exists but its summary values are hard-coded placeholders.
- Repository page supports listing, searching/filtering, create/edit/delete through the repository API service.
- Remaining navigation pages currently render a generic placeholder component.

### Tests

The owner reported that after correcting the unauthenticated findings test to expect HTTP `401` (the actual behavior of the HTTP bearer authentication dependency), the full backend test suite passed. The expected current suite count from the supplied snapshot is 32 tests: 9 auth + 7 repository + 7 scan + 9 findings. Claude must rerun tests locally before relying on this baseline.

## Implemented but intentionally incomplete

- `POST /api/v1/scans/repositories/{repository_id}` creates a scan row and enqueues `sentinel.process_scan`.
- The current `process_scan` Celery task transitions the scan to `running`, then to `failed` with a message that scanner pipeline is not configured. It performs no repository analysis.
- Scan cancellation updates the database status. Actual Celery task revocation/termination and race-safe cancellation are not yet implemented.
- Repository records are metadata entered through the application/API. There is no completed GitHub OAuth or repository clone/sync implementation.
- Findings APIs can read persisted findings, but no scanner currently creates real findings.

## Not implemented

- GitHub OAuth, GitHub App installation, API synchronization, secure source checkout/staging.
- Scanner engine and adapters for Bandit, Gitleaks, Semgrep, or Trivy.
- Docker sandbox/orchestration for untrusted repository analysis.
- AI provider abstraction, prompt design, code-context minimization, AI explanations, suggested patches.
- Frontend authentication/session handling.
- Functional Scans, Vulnerabilities, Code Review, Reports, and Settings pages.
- Live Dashboard statistics and charts.
- Finding lifecycle states (open/confirmed/false-positive/fixed), triage, comments, suppression rules.
- Production deployment configuration, observability, workspace/RBAC model, billing, and multi-tenant operational hardening.

## Current known technical risks / debt

1. The Celery worker currently runs as a normal worker process and scanner execution must not be added directly to the host process.
2. Scan cancellation does not revoke a running Celery task.
3. Scan creation commits the database record before queueing. If enqueue fails, the route marks the scan failed; this flow should be reviewed for transaction/race correctness.
4. No outbox pattern exists for reliable DB-to-broker delivery.
5. `Scan.commit_hash` validation currently accepts 7–40 hexadecimal characters (SHA-1-style upper bound); SHA-256 Git object IDs are not supported by the schema yet.
6. Test fixtures create/drop tables with `Base.metadata.create_all/drop_all` against `sentinel_test_db`; they do not validate Alembic migration application.
7. The project requirements are pinned but include a Starlette/httpx TestClient deprecation warning. It is non-blocking; do not blindly upgrade framework dependencies without compatibility tests.
8. The current frontend API client does not show an authentication-token injection/session flow in the supplied snapshot. Repository requests may require further auth wiring.

## Immediate next milestone

Implement scanner contracts and pure Bandit/Gitleaks parsers first, with synthetic fixtures and redaction tests. Then design the sandbox execution boundary. Do not integrate actual scanning into Celery until the isolation boundary has been reviewed and tested.
