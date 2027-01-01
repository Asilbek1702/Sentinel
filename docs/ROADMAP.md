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

## M1 — Scanner contracts and parsers

- [ ] Define internal normalized finding DTO and scanner result contract
- [ ] Add Bandit JSON parser with synthetic fixtures
- [ ] Add Gitleaks JSON parser with synthetic fixtures
- [ ] Map severity/confidence consistently
- [ ] Generate deterministic SHA-256 fingerprints
- [ ] Normalize repository-relative paths and line numbers
- [ ] Redact secrets and bound all untrusted output
- [ ] Unit tests for malformed JSON, empty output, large output, invalid paths, duplicates, and redaction

**Exit criteria:** parsers and normalizer work without Docker or network; all tests pass; no raw secret survives into normalized DTOs.

## M2 — Secure source staging and Docker sandbox

- [ ] Define trusted source-staging interface
- [ ] Restrict Git checkout behavior (no submodules/hooks/scripts)
- [ ] Enforce repository/file/history size limits
- [ ] Handle symlinks and path traversal safely
- [ ] Build/pin trusted scanner image(s)
- [ ] Implement disposable container runner with network disabled and resource limits
- [ ] Mount source read-only; do not mount credentials or Docker socket
- [ ] Capture bounded output and guarantee cleanup
- [ ] Add Docker integration/security tests

**Exit criteria:** controlled synthetic repository can be scanned in disposable container; malicious test inputs cannot execute code, access network, escape mount, or exhaust unbounded resources.

## M3 — Celery scanner pipeline

- [ ] Replace placeholder `process_scan` with orchestrated scanner workflow
- [ ] Run Bandit and Gitleaks based on scan type
- [ ] Normalize/redact results before persistence
- [ ] Persist findings idempotently using `(scan_id, fingerprint)`
- [ ] Handle no findings as successful scan
- [ ] Record tool failures separately from application failures
- [ ] Make retries and duplicate task delivery safe
- [ ] Implement real cancellation/timeout behavior
- [ ] Review enqueue transaction and consider transactional outbox

**Exit criteria:** API-created scan completes against a controlled fixture repository and findings are visible through the existing API; failed tools produce safe, actionable scan status.

## M4 — Additional scanners

- [ ] Semgrep adapter and ruleset strategy
- [ ] Trivy adapter for dependencies/configurations
- [ ] Tool version pinning and update process
- [ ] Unified deduplication and severity policy
- [ ] Scanner capability matrix and scan-type mapping

## M5 — Git provider integration

- [ ] Choose GitHub App or OAuth architecture
- [ ] Implement least-privilege authorization and token lifecycle
- [ ] Repository discovery/sync and remote validation
- [ ] Secure source staging with credential isolation
- [ ] Branch/commit selection and webhook strategy
- [ ] Tests for private repo access, revocation, SSRF, and permission boundaries

## M6 — AI review layer

- [ ] Provider abstraction and configuration
- [ ] Structured Pydantic output schema
- [ ] Minimal redacted finding context
- [ ] Explanations, risk context, and remediation guidance
- [ ] Prompt-injection defenses and output validation
- [ ] Cost, token, timeout, retry, and rate limits
- [ ] AI review tests and provider failure handling

## M7 — Frontend product workflows

- [ ] Authentication/session UX and secure token handling
- [ ] Live Dashboard statistics and activity
- [ ] Scans list/detail/status/progress/cancel
- [ ] Vulnerabilities list, filters, details, triage lifecycle
- [ ] Code Review AI explanations and remediation
- [ ] Reports generation/download
- [ ] Settings and provider/repository configuration
- [ ] Loading, empty, error, and permission states
- [ ] Responsive/accessibility review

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
