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
                                       +-- currently placeholder only
```

## Backend layers

- `app/api/v1/`: HTTP routing, request validation, dependency injection, HTTP status mapping.
- `app/api/deps.py`: bearer-token authentication and active-user resolution.
- `app/core/`: environment settings, password hashing, JWT creation/decoding.
- `app/db/`: SQLAlchemy `Base`, engine, session factory, dependency.
- `app/models/`: persistence models and relationships.
- `app/schemas/`: Pydantic request/response contracts.
- `app/services/`: business logic and owner-scoped data access.
- `app/workers/`: Celery app and asynchronous task entry points.
- `alembic/`: schema migration history.
- `tests/`: API tests using a separate test database and dependency overrides.

Keep API handlers thin. Scanner adapters and normalization should live in dedicated packages/modules rather than being embedded in route handlers or Celery task code.

## Current data flow

### Authentication

1. Registration validates email/password and stores an Argon2 hash.
2. Login verifies the password and issues an access JWT plus a random refresh token.
3. Refresh tokens are hashed before database persistence and rotated on refresh.
4. Protected endpoints use `HTTPBearer` and `get_current_user` to validate the JWT and load an active user.

### Repository metadata

1. Authenticated user submits repository metadata.
2. Repository service stores it with `user_id` from the authenticated principal, never from request payload.
3. Reads, updates, and deletes are scoped to that user.

Important: a repository row is currently metadata only. It does not prove that SENTINEL has fetched the remote repository or has credentials to access it.

### Scan lifecycle

1. Authenticated user requests a scan for an owned repository.
2. API creates a `Scan` row in `queued` state.
3. API enqueues `sentinel.process_scan` in Celery and stores the task ID.
4. Current worker marks the scan `running`, then `failed` because scanner pipeline is not configured.

Expected future lifecycle: `queued -> running -> completed|failed|cancelled`, with real scanner execution inside a controlled isolation boundary.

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
- `src/pages/`: dashboard, repositories, placeholder pages.
- `src/lib/api.ts`: Axios client, base URL from `VITE_API_URL` or local default.
- `src/services/repositoryService.ts`: repository API calls.

The current UI has no completed authentication/session flow. Do not assume authenticated API calls work end-to-end from a fresh browser session until this is implemented and tested.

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
