# Project status

Last documentation baseline: 2027-01-01. This document describes the repository after milestones M1 (scanner contracts and parsers), M2 (source staging and sandbox), M3 (Celery pipeline), public GitHub checkout (first part of M5), and the first part of M7 (frontend workflows).

## Implemented

### Backend foundation

- FastAPI application and health endpoints: `/`, `/health`, `/health/db`, `/health/redis`.
- Settings loaded from the repository-root `.env` via `pydantic-settings`.
- SQLAlchemy database engine/session using PostgreSQL + psycopg.
- Alembic migration chain; head is `7c2e9a41d6b3`.
- User registration/login, Argon2 password hashing, JWT access tokens, hashed refresh-token storage, refresh rotation, revocation, and current-user dependency.
- Repository metadata CRUD, filtering, and per-user ownership scoping.
- Scan record creation/list/detail/cancel API and Celery enqueue integration.
- Celery app configured with Redis broker/backend, JSON serialization, UTC, late acknowledgements, prefetch multiplier 1, and task time limits.
- Finding model, Pydantic schemas, service layer, and authenticated list/detail APIs with owner scoping, filters, and pagination.

### Scanner contracts and parsers (M1)

- `app/scanners/` contains the normalized finding contract, secret redaction, path/line normalization, fingerprints, and pure parsers for Bandit and Gitleaks v8 JSON reports.
- Invalid records, duplicates, files the tool could not analyze, and truncation are counted in `ScannerParseResult`. `is_partial` means an empty result must not be presented as "clean".
- Parsers are tested with synthetic fixtures and, through the Docker tests, with real Bandit 1.9.4 and Gitleaks 8.30.1 output.

### Source staging and sandbox (M2)

- `app/scanners/staging.py` makes a bounded temporary copy of a local directory. Links, junctions, special files, and oversized files are skipped and counted; `.git` is never copied; total limits fail the staging.
- `app/scanners/sandbox.py` runs a fixed command in a disposable, network-less, read-only, unprivileged container with resource, output, and time limits.
- `app/scanners/engine.py` runs one scanner on a staged tree and returns its `ScannerParseResult`.
- `backend/scanner-image/` holds the image definition, pinned by digest and hashes (linux/amd64). It is built locally.

### Scan pipeline (M3)

- `sentinel.process_scan` claims a queued scan, stages the source, runs the tools for the scan type, and stores findings and the final status in one transaction (`app/services/scan_pipeline.py`).
- `SCANNER_FIXTURE_DIR` is a development override: if it is set, every scan analyzes that directory instead of the repository and says so in `warning_message`.
- If a tool fails, the scan is `failed` and names the tool; findings of the other tools are kept. Skipped or unparsable files are reported in `warning_message`.
- Cancelling a running scan stops its container within a few seconds and stores no findings.
- Scans still `running` after 30 minutes are failed as interrupted, and their leftover staging directories are deleted. This runs when a worker starts and about 31 minutes after each scan.
- Verified end to end on 2027-01-01 with a real API process, Celery worker, and containers against temporary databases, including cancellation and a 700-file tree. Recovery after killing a worker is covered by unit tests only.

### Public GitHub checkout (M5, first part)

- Scans download the repository from its `https://github.com/owner/name` URL. Other hosts, URLs with credentials, and private repositories fail with an explanation.
- `app/scanners/checkout.py` validates the URL, branch, and commit. Git runs in its own container (`backend/checkout-image/`) without mounts or credentials, fetches one commit, and streams it as a tar archive. Hooks, filters, and submodules never run.
- The repository cannot hide files with `export-ignore` or alter them with other Git attributes. Submodules, links, and oversized files are skipped and reported.
- The analyzed commit is stored in `scans.commit_hash`.
- Checked on 2027-01-01 through the API with this repository, `pallets/flask`, and `psf/requests` (8-9 seconds each). `django/django` (7,135 files) took about 2 minutes when its stages were run directly.

### Frontend

- React + TypeScript + Vite application shell.
- Dark application layout with header/sidebar.
- Registration, sign-in, and sign-out. The access token is kept in memory and the refresh token in an HttpOnly cookie; the session survives reloads and is renewed automatically.
- Dashboard with real counts, recent scans, and findings by severity (`GET /dashboard/`).
- Repository page supports listing, searching/filtering, create/edit/delete, and starting a scan.
- Scans: list, details, live status by polling, start, cancel, errors, and warnings.
- Vulnerabilities: current findings with severity, tool, and repository filters, sorted by severity, and a detail page with a link to the exact line on GitHub.
- "Current" findings are those of the latest completed scan per repository and tool, so repeated scans do not count a problem twice.
- Code Review, Reports, and Settings still render a placeholder.
- Checked in a browser on 2027-01-01 against a real API, worker, and `pallets/flask`, including a failed and a cancelled scan, an expired access token, several pages loading at once, and a 375 px wide screen. There are no automated frontend tests.

### Tests

Verified locally on 2027-01-01 (Python 3.11, PostgreSQL 17): 288 passed = 9 auth + 8 browser session + 12 dashboard and findings summary + 7 repository + 7 scan + 9 findings + 1 scanner persistence + 32 scan pipeline + 203 scanner unit tests. 3 staging tests were skipped on Windows (symbolic links and FIFOs); the same cases were checked once manually in a Linux container. The 19 Docker tests, two of which contact GitHub, run separately and passed. The unauthenticated findings test still expected `403` in the repository although it had been reported as corrected; it now expects the actual `401`. Rerun tests locally before relying on this baseline.

## Implemented but intentionally incomplete

- `POST /api/v1/scans/repositories/{repository_id}` creates a scan row and enqueues `sentinel.process_scan`.
- Only public GitHub repositories can be scanned. The `dependencies` scan type always fails as unsupported (M4).
- Repository records are metadata entered through the application/API. There is no GitHub authorization, discovery, or sync, so metadata is not verified against GitHub.

## Not implemented

- GitHub App installation, API synchronization, and private repositories.
- Semgrep and Trivy.
- AI provider abstraction, prompt design, code-context minimization, AI explanations, suggested patches.
- Functional Code Review, Reports, and Settings pages.
- Automated frontend tests, password reset, and email verification.
- Finding lifecycle states (open/confirmed/false-positive/fixed), triage, comments, suppression rules.
- Production deployment configuration, observability, workspace/RBAC model, billing, and multi-tenant operational hardening.

## Current known technical risks / debt

1. The Celery worker currently runs as a normal worker process and scanner execution must not be added directly to the host process.
2. Resolved in M3: cancellation stops the running scanner.
3. Scan creation commits the database record before queueing. If enqueue fails, the route marks the scan failed; this flow should be reviewed for transaction/race correctness.
4. No outbox pattern exists for reliable DB-to-broker delivery. A scan whose queue message is lost stays `queued` until the user cancels it.
5. `Scan.commit_hash` validation currently accepts 7–40 hexadecimal characters (SHA-1-style upper bound); SHA-256 Git object IDs are not supported by the schema yet.
6. Test fixtures create/drop tables with `Base.metadata.create_all/drop_all` against `sentinel_test_db`; they do not validate Alembic migration application.
7. The project requirements are pinned but include a Starlette/httpx TestClient deprecation warning. It is non-blocking; do not blindly upgrade framework dependencies without compatibility tests.
8. Resolved in M7: the frontend authenticates its requests.
9. Resolved in M3: status changes are conditional and cannot overwrite a cancellation.
10. Resolved in M3: interrupted scans are failed after 30 minutes. They are not restarted automatically.
11. Redis has no password. It is published on `127.0.0.1` only; containers created before this change must be recreated.
12. Redaction cannot recognise every secret. Bandit snippets are therefore limited to the reported line with string literals masked and comments removed.
13. `backend/migration_check.sql` is a generated UTF-16 artifact that no code uses.
14. The worker needs access to the Docker daemon, which is equivalent to root on that host. Use a dedicated scanner host in production. A worker that itself runs in a container would need staging paths valid on the Docker host.
15. The image tag is local and mutable. Production should reference a registry image by digest.
16. If a worker is killed, its container ends by itself after the timeout, but the `sentinel-scan-*` directory in the system temp folder remains for 30 minutes or more until the cleanup task removes it.
17. The checkout container can reach any network address, including the local network. It only runs Git against a fixed `https://github.com` URL with redirects disabled, but production should restrict its egress to GitHub.
18. Any registered user can start downloads and scans; there are no rate limits yet (M8).
19. Repositories whose single-commit download or scan exceeds the limits fail instead of being scanned partially. Files stored in Git LFS are scanned only as pointers.
20. Bandit reports every `assert` in test files (B101, low), which dominates the findings of typical projects. Triage and suppression do not exist yet.
21. Git history is not scanned for secrets, because only the staged files are available to Gitleaks.
22. Sign-in has no rate limit, and signing out does not invalidate the current access token, which stays valid until it expires (30 minutes by default).

## Immediate next milestone

M4: Semgrep and Trivy. Private repositories need a registered GitHub App.
