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

## Scanner parsing policy (M1, pending owner confirmation)

These policies are implemented in `app/scanners/`. They are not persisted anywhere yet, so they can still be changed freely.

- **Bandit severity:** `HIGH/MEDIUM/LOW` map to `high/medium/low`, `UNDEFINED` to `info`. Bandit never produces `critical`. Confidence maps the same way, with `UNDEFINED` becoming `low`.
- **Gitleaks severity:** the tool reports none. Default is `high` severity and `high` confidence; private keys and AWS, GitHub, GitLab, and Stripe credentials are `critical`; `generic-api-key` is `medium` with `low` confidence.
- **Fingerprint v1:** SHA-256 over version, tool, rule, path, line, column, and commit. It identifies a finding within one scan and changes when lines move. It contains neither code nor secret data, since a hash of a weak secret can be brute-forced.
- **Snippets:** Gitleaks findings and Bandit password rules (B105-B107) always store `[REDACTED]`. Other Bandit findings store only the reported line, with string literals masked and comments removed.
- **Invalid records:** dropped and counted; they do not fail the whole report.

## Scanner execution (M2)

- **Image:** own Dockerfile in `backend/scanner-image/`, with the base image pinned by digest and all tools by SHA-256. Built locally under a versioned tag and run with `--pull=never`.
- **The repository cannot influence the scan:** `.bandit`, `.gitleaks.toml`, `.gitleaksignore`, `# nosec`, and `gitleaks:allow` are ignored. Legitimate suppressions therefore show up as findings until triage exists.
- **Secrets stay in the container:** Gitleaks runs with `--redact=100`, tool diagnostics are discarded, and Docker logging is disabled.
- **Docker CLI** is called with an argument list, so no new Python dependency is needed.

## Scan pipeline (M3)

- **Test directory:** `SCANNER_FIXTURE_DIR` replaces the repository for development. Off by default, set only by the server operator, and disclosed in every scan result.
- **A failed tool fails the scan**, but findings of the other tools are kept.
- **Cancellation by polling:** the worker checks the scan status about every 2 seconds and removes the container. Celery's `revoke(terminate=True)` does not work with the `solo` pool used on Windows.
- **Interrupted scans are failed, not retried,** because restarting automatically could repeat a crash endlessly.
- **Outbox deferred:** if queueing fails, the API marks the scan failed. The remaining gap (the API process dying between commit and enqueue) leaves a `queued` scan that the user can cancel. Revisit before production.

## Repository checkout (M5)

- **Public GitHub first, without credentials.** Only `https://github.com` is accepted, so a URL cannot point to internal services.
- **Git in a separate container** instead of GitHub's archive download: archives honour the repository's own `export-ignore`, which would let it hide files from the scan.
- **One commit, no history.** Secrets that exist only in older commits are not found.
- **Private repositories:** GitHub App recommended over OAuth (read-only, selected repositories, short-lived tokens). Needs the owner to register the app.

## Browser session (M7)

- **Refresh token in an HttpOnly cookie, access token in memory.** Scripts on the page cannot read the long-lived token. `/auth/login` stays unchanged for API clients.
- **Same origin for frontend and API** through a proxy, so the cookie can be `SameSite=Strict`, which prevents CSRF.
- **Current findings** come from the latest completed scan per repository and tool, whatever its branch.
- **Polling instead of WebSockets** for scan progress, because scans take seconds to minutes.

## Decisions still required

- GitHub integration model: GitHub App vs OAuth app and exact least-privilege scopes.
- Remote repository checkout and credential isolation.
- Registry and release process for the scanner image.
- Tracking the same finding across scans when lines move (fingerprint v1 does not).
- Whether to introduce Finding status/triage history and workspace-level ownership.
- AI provider selection, data retention, and user consent/privacy controls.
- Transactional outbox before production.
- Production secret manager, deployment target, and observability stack.

Claude Code must not silently decide these items if the choice materially changes security, data model, cost, or external permissions. Present a concise decision proposal first.
