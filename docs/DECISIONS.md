# Technical decisions and constraints

This file records decisions already visible in the code or explicitly established for the project. It is not a list of speculative implementation choices.

## Current decisions

1. **Backend framework:** FastAPI with thin route handlers and service-layer business logic.
2. **Persistence:** PostgreSQL through SQLAlchemy; Alembic owns schema evolution.
3. **Password hashing:** Argon2.
4. **Authentication:** short-lived JWT access token plus opaque refresh token stored as SHA-256 hash and rotated/revoked.
5. **Async jobs:** Celery with Redis broker/backend.
6. **Finding deduplication:** unique `(scan_id, fingerprint)` constraint.
7. **Tenant boundary:** repositories are owned by users; scan/finding access is derived through repository ownership.
8. **Scanner safety:** untrusted repository code must not execute in the API/worker host. Real scanners must run in a disposable, restricted environment.
9. **Secret handling:** raw detected secret values must never be persisted or sent to AI. Redact before logs, DB, API, task result, or AI request.
10. **Frontend:** React + TypeScript + Vite, TanStack Query, Axios, React Router, Tailwind CSS v4.

## Decisions still required

- GitHub integration model: GitHub App vs OAuth app and exact least-privilege scopes.
- Repository source staging architecture and credential isolation.
- Scanner image build/release/pinning strategy.
- Exact Bandit/Gitleaks severity and confidence mapping policy.
- Fingerprint stability policy across scanner versions and line movement.
- Whether to introduce Finding status/triage history and workspace-level ownership.
- AI provider selection, data retention, and user consent/privacy controls.
- Transactional outbox and robust cancellation strategy for Celery.
- Production secret manager, deployment target, and observability stack.

Claude Code must not silently decide these items if the choice materially changes security, data model, cost, or external permissions. Present a concise decision proposal first.
