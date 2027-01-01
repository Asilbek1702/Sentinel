# Roadmap

This roadmap describes intended work, not a claim that these features already exist. Keep it updated as milestones are completed.

## M0 — Foundation (implemented in current snapshot)

- [x] FastAPI app and health checks
- [x] PostgreSQL + SQLAlchemy + Alembic
- [x] Registration/login, Argon2, JWT access tokens
- [x] Refresh token hashing, rotation, revocation
- [x] Owner-scoped repository metadata CRUD
- [x] Scan records and Celery enqueue lifecycle
- [x] Finding model, schemas, owner-scoped read APIs
- [x] Backend tests (owner reported full suite passing)

## M1 — Scanner contracts and parsers (implemented)

- [x] Define internal normalized finding DTO and scanner result contract
- [x] Add Bandit JSON parser with synthetic fixtures
- [x] Add Gitleaks JSON parser with synthetic fixtures
- [x] Map severity/confidence consistently
- [x] Generate deterministic SHA-256 fingerprints
- [x] Normalize repository-relative paths and line numbers
- [x] Redact secrets and bound all untrusted output
- [x] Unit tests for malformed JSON, empty output, large output, invalid paths, duplicates, and redaction

**Exit criteria:** parsers and normalizer work without Docker or network; all tests pass; no raw secret survives into normalized DTOs.

## M2 — Secure source staging and Docker sandbox (implemented)

- [x] Define trusted source-staging interface
- [x] Restrict Git checkout behavior (no submodules/hooks/scripts)
- [x] Enforce repository/file size limits (only one commit is fetched)
- [x] Handle symlinks and path traversal safely
- [x] Build/pin trusted scanner image(s)
- [x] Implement disposable container runner with network disabled and resource limits
- [x] Mount source read-only; do not mount credentials or Docker socket
- [x] Capture bounded output and guarantee cleanup
- [x] Add Docker integration/security tests

**Exit criteria:** controlled synthetic repository can be scanned in disposable container; malicious test inputs cannot execute code, access network, escape mount, or exhaust unbounded resources.

## M3 — Celery scanner pipeline (implemented)

- [x] Replace placeholder `process_scan` with orchestrated scanner workflow
- [x] Run Bandit and Gitleaks based on scan type
- [x] Normalize/redact results before persistence
- [x] Persist findings idempotently using `(scan_id, fingerprint)`
- [x] Handle no findings as successful scan
- [x] Record tool failures separately from application failures
- [x] Make retries and duplicate task delivery safe
- [x] Implement real cancellation/timeout behavior
- [x] Review enqueue transaction and consider transactional outbox (reviewed: outbox deferred, see `DECISIONS.md`)

**Exit criteria:** API-created scan completes against a controlled fixture repository and findings are visible through the existing API; failed tools produce safe, actionable scan status.

## M4 — Additional scanners

- [ ] Semgrep adapter and ruleset strategy
- [ ] Trivy adapter for dependencies/configurations
- [ ] Tool version pinning and update process
- [ ] Unified deduplication and severity policy
- [ ] Scanner capability matrix and scan-type mapping

## M5 — Git provider integration (public GitHub repositories implemented)

- [ ] Choose GitHub App or OAuth architecture
- [ ] Implement least-privilege authorization and token lifecycle
- [ ] Repository discovery/sync and remote validation
- [x] Secure checkout of public GitHub repositories without credentials
- [ ] Credential isolation for private repositories
- [x] Branch/commit selection
- [ ] Webhook strategy
- [x] Tests for SSRF and hostile repository content
- [ ] Tests for private repo access, revocation, and permission boundaries

## M6 — AI review layer

- [ ] Provider abstraction and configuration
- [ ] Structured Pydantic output schema
- [ ] Minimal redacted finding context
- [ ] Explanations, risk context, and remediation guidance
- [ ] Prompt-injection defenses and output validation
- [ ] Cost, token, timeout, retry, and rate limits
- [ ] AI review tests and provider failure handling

## M7 — Frontend product workflows

- [x] Authentication/session UX and secure token handling
- [x] Live Dashboard statistics and activity
- [x] Scans list/detail/status/progress/cancel
- [x] Vulnerabilities list, filters, details
- [ ] Vulnerability triage lifecycle
- [ ] Code Review AI explanations and remediation
- [ ] Reports generation/download
- [ ] Settings and provider/repository configuration
- [ ] Loading, empty, error, and permission states
- [ ] Responsive/accessibility review
- [ ] Automated frontend tests

## M8 — Production readiness

- [ ] Workspace/RBAC and tenant isolation review
- [ ] Rate limiting and audit logs
- [ ] Secret management and key rotation
- [ ] Observability, metrics, tracing, alerting
- [ ] Backup/restore and retention policy
- [ ] CI pipeline and dependency/container scanning
- [ ] Deployment manifests, TLS, reverse proxy, worker scaling
- [ ] Load, abuse, and security testing

## Priority rule

Do not build AI explanations or elaborate dashboard metrics on top of fake scan data. Prioritize a trustworthy scanner pipeline and data correctness first.
