# Architecture

## Product intent

SENTINEL is intended to analyze source repositories with security tools, normalize findings, and optionally use an AI layer to explain findings and recommend remediation. The current repository contains the application foundation, not the complete product.

## Current high-level architecture

```text
Browser (React / TypeScript / Vite)
        |
        | HTTP / JSON (Axios)
        v
FastAPI application (:8000)
  |       |        |         |
 Auth  Repos     Scans    Findings
  |       |        |         |
  +-------+--------+---------+
          SQLAlchemy
              |
         PostgreSQL

Scan API --enqueue--> Redis broker --> Celery worker
                                       |
                                       +-- staging -> sandbox -> findings
```

## Backend layers

- `app/api/v1/`: HTTP routing, request validation, dependency injection, HTTP status mapping.
- `app/api/deps.py`: bearer-token authentication and active-user resolution.
- `app/core/`: environment settings, password hashing, JWT creation/decoding.
- `app/db/`: SQLAlchemy `Base`, engine, session factory, dependency.
- `app/models/`: persistence models and relationships.
- `app/schemas/`: Pydantic request/response contracts.
- `app/services/`: business logic and owner-scoped data access. `scan_pipeline.py` orchestrates a scan for the worker.
- `app/scanners/`: scanner engine. Pure output processing: `contracts.py` (finding contract and limits), `redaction.py`, `normalization.py` (paths, fingerprints, record collection), `bandit.py`, `gitleaks.py`. Execution: `checkout.py` (GitHub download), `staging.py` (sanitized source copy), `sandbox.py` (container isolation), `engine.py` (fixed commands).
- `scanner-image/`, `checkout-image/`: pinned container images. Scanner containers see source but have no network; the checkout container has a network but no mounts.
- `app/workers/`: Celery app and asynchronous task entry points.
- `alembic/`: schema migration history.
- `tests/`: API tests using a separate test database and dependency overrides.

Keep API handlers thin. Scanner adapters and normalization should live in dedicated packages/modules rather than being embedded in route handlers or Celery task code.

## Current data flow

### Authentication

1. Registration validates email/password and stores an Argon2 hash.
2. Login verifies the password and issues an access JWT plus a random refresh token.
3. Refresh tokens are hashed before database persistence and rotated on refresh.
4. The browser uses `/auth/session` instead: the same credentials and rotation, but the refresh token is only ever sent in an HttpOnly, `SameSite=Strict` cookie limited to that path.
5. Protected endpoints use `HTTPBearer` and `get_current_user` to validate the JWT and load an active user.

### Repository metadata

1. Authenticated user submits repository metadata.
2. Repository service stores it with `user_id` from the authenticated principal, never from request payload.
3. Reads, updates, and deletes are scoped to that user.

Important: a repository row is user-entered metadata. It does not prove that the remote repository exists or is accessible; that is only discovered when a scan downloads it.

### Scan lifecycle

1. Authenticated user requests a scan for an owned repository.
2. API creates a `Scan` row in `queued` state.
3. API enqueues `sentinel.process_scan` in Celery and stores the task ID.
4. The worker atomically moves the scan from `queued` to `running`. A duplicate delivery cannot start it again.
5. The source is staged and each tool runs in its own container. The worker polls the scan status and stops the container if the scan was cancelled.
6. Findings and the final status are written in one transaction, only if the scan is still `running`.

Lifecycle: `queued -> running -> completed|failed|cancelled`. `completed` means every requested tool finished; `warning_message` lists what was not covered. The source is the public GitHub repository, or the directory in `SCANNER_FIXTURE_DIR` if that development setting is present.

### Findings

- Findings belong to a scan.
- A finding is only visible when its scan's repository belongs to the current user.
- `(scan_id, fingerprint)` is unique to prevent duplicate findings within one scan.
- `code_snippet` is nullable and must contain redacted, bounded context only. Raw secret values must never be persisted.

## Planned scanner architecture

The target architecture should separate trusted orchestration from untrusted source analysis:

```text
API -> PostgreSQL scan row -> Redis/Celery orchestrator
                                  |
                         trusted source staging
                                  |
                      disposable scanner container
                       /          |          \
                    Bandit     Gitleaks    other tools
                                  |
                         bounded JSON output
                                  |
                   parser + validator + redactor
                                  |
                    normalized Finding DTOs
                                  |
                    owner-scoped persistence
```

All steps exist today. Parsers take raw report bytes plus the fixed source mount path and return a `ScannerParseResult`. An unusable report raises `ScannerOutputError`, whose message never contains scanner output.

### Trust boundaries

- **Orchestrator:** trusted application code; may access DB/Redis but should not run repository code.
- **Source staging:** obtains a bounded snapshot through a controlled Git operation. No submodules, hooks, package scripts, or build steps. Remote access and credentials must be tightly scoped.
- **Scanner container:** untrusted-input execution boundary. Fixed trusted image and command only. No network, no credentials, no Docker socket, read-only source mount, no privileged mode, dropped capabilities, `no-new-privileges`, CPU/memory/PID limits, bounded output, and timeout.
- **Parser:** treats all scanner output as untrusted. Validates schema and lengths, normalizes paths, redacts secrets, rejects malformed/oversized output.
- **Persistence:** stores only normalized data and safe snippets.
- **AI layer (future):** receives minimal redacted context only. Repository text and scanner output are data, never instructions.

## Frontend architecture

- `src/App.tsx`: route definitions.
- `src/layouts/AppLayout.tsx`: shared shell.
- `src/components/layout/`: header/sidebar.
- `src/components/repositories/`: repository cards and modals.
- `src/components/auth/`: session provider and route guard.
- `src/components/scans/`, `src/components/findings/`, `src/components/common/`: scan, finding, and shared elements.
- `src/pages/`: sign-in, dashboard, repositories, scans, vulnerabilities, placeholder pages.
- `src/lib/api.ts`: Axios client and session handling.
- `src/services/`: one file per API resource.

The frontend always calls `/api/v1` on its own origin. Vite proxies it to the API during development; production needs a reverse proxy that does the same. This keeps the session cookie same-site.

The access token exists only in memory. On a `401` the client renews it once, shared by all waiting requests and, through a browser lock, by all tabs, because each refresh token works only once. If renewal is rejected, cached data is cleared and the user returns to the sign-in page. Filters are stored in the URL. Active scans are polled every 2-5 seconds.

## Design direction

Dark developer-focused interface inspired by Linear, GitHub Security, and Raycast. Existing palette:

- Background: `#101318`
- Surface: `#191F27`
- Border: `#303741`
- Primary text: `#F1F4F7`
- Secondary text: `#A3ADBA`
- Accent: `#65C99A`
- Severity: Critical red, High orange, Medium blue, Low green; Info neutral.

Keep visual language consistent and avoid generic AI-generated dashboard filler. Prefer useful data density, clear severity hierarchy, accessible contrast, loading/empty/error states, and responsive layouts.
