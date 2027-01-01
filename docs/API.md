# API reference (current implementation)

Base URL: `http://127.0.0.1:8000/api/v1`
Interactive OpenAPI docs: `http://127.0.0.1:8000/docs`

Protected endpoints use `Authorization: Bearer <access_token>`. Missing/invalid bearer authentication returns `401` in the current implementation.

## Health and root endpoints

| Method | Path | Auth | Purpose |
|---|---|---:|---|
| GET | `/` | No | Application name/version/status |
| GET | `/health` | No | Basic liveness |
| GET | `/health/db` | No | PostgreSQL connectivity |
| GET | `/health/redis` | No | Redis connectivity |

## Authentication

| Method | Path | Auth | Purpose |
|---|---|---:|---|
| POST | `/auth/register` | No | Register with email and password (8–128 chars) |
| POST | `/auth/login` | No | Login; returns access and refresh tokens |
| POST | `/auth/refresh` | No | Rotate refresh token and issue a new token pair |
| GET | `/auth/me` | Yes | Return current active user |
| POST | `/auth/logout` | No bearer requirement in current route | Revoke supplied refresh token |
| POST | `/auth/session` | No | Browser login; returns an access token and sets the refresh cookie |
| POST | `/auth/session/refresh` | Cookie | Rotate the refresh cookie and return a new access token |
| DELETE | `/auth/session` | Cookie | Revoke the refresh token and delete the cookie (204) |

`/auth/session` is for the web frontend. The refresh token never appears in its responses, only in the `HttpOnly` cookie `sentinel_refresh` (`Secure` when `DEBUG` is false).

Request examples:

```json
POST /auth/register
{
  "email": "developer@example.com",
  "password": "replace-with-a-test-password"
}
```

```json
POST /auth/login
{
  "email": "developer@example.com",
  "password": "replace-with-a-test-password"
}
```

The token response contains `access_token`, `refresh_token`, and `token_type`. Do not paste real tokens into logs, issues, or AI chats.

## Repositories

All repository endpoints require authentication and are scoped to the current user.

| Method | Path | Purpose |
|---|---|---|
| GET | `/repositories/` | List repositories; optional `search`, `language`, `skip`, `limit` |
| POST | `/repositories/` | Create repository metadata |
| GET | `/repositories/{repository_id}` | Get one owned repository |
| PATCH | `/repositories/{repository_id}` | Update owned repository metadata |
| DELETE | `/repositories/{repository_id}` | Delete owned repository (204) |

Create payload fields: `name`, `full_name`, optional `description`, `language`, `language_color`, `default_branch`, `visibility`, `status`, `stars`, `url`. `visibility` is `private|public`; `status` is `connected|disconnected`.

This is metadata CRUD: the API does not check that the repository exists. Scans use `url`, `default_branch`, and nothing else from it.

## Scans

All scan endpoints require authentication and operate only on repositories owned by the current user.

| Method | Path | Purpose |
|---|---|---|
| POST | `/scans/repositories/{repository_id}` | Create scan and enqueue Celery task; returns 202 |
| GET | `/scans/` | List scans; optional `repository_id`, `status`, `skip`, `limit` |
| GET | `/scans/{scan_id}` | Get scan details |
| POST | `/scans/{scan_id}/cancel` | Mark queued/running scan cancelled |

`scan_type`: `full|sast|secrets|dependencies`; defaults to `full`. `branch` is optional in request; `commit_hash` accepts 7–40 hexadecimal characters.

The response contains two nullable texts: `error_message` (why the scan failed) and `warning_message` (what a finished scan did not cover). A `completed` scan with a `warning_message` must not be presented as clean without showing it. A `failed` scan may still have findings from the tools that succeeded.

A scan downloads the repository from its `url`, which must be a public `https://github.com/owner/name` address. If `commit_hash` is given it must be the full 40 characters to be scanned, and it takes precedence over `branch`. Afterwards `commit_hash` contains the analyzed commit. `dependencies` scans always fail as unsupported.

Cancelling a running scan stops its scanner within a few seconds and discards its findings. Cancelling a finished scan returns `404`.

## Findings

All findings endpoints require authentication. Ownership is resolved through finding -> scan -> repository -> user.

| Method | Path | Purpose |
|---|---|---|
| GET | `/findings/` | List current user's findings; filters: `repository_id`, `scan_id`, `severity`, `tool`, `latest_only`, `skip`, `limit`; `sort`: `newest` (default) or `severity` |
| GET | `/findings/summary` | Counts by severity and tool; filters: `repository_id`, `scan_id`, `tool`, `latest_only` |
| GET | `/findings/scans/{scan_id}` | List findings for one owned scan; filters: `severity`, `tool`, `skip`, `limit` |
| GET | `/findings/{finding_id}` | Get one finding detail |

Severity values: `critical|high|medium|low|info`. Confidence values: `high|medium|low`. List responses use `{items,total,skip,limit}`. Scans and findings include `repository_name`; findings also include `repository_id`.

`latest_only=true` keeps the findings of the latest completed scan per repository and tool. Without it, every repeated scan adds its findings again.

## Dashboard

`GET /dashboard/` (authenticated) returns `{repositories,scans,active_scans,findings}` for the current user. `findings` is a summary with `latest_only=true`.

## Error behavior

- `401`: missing, invalid, expired, or otherwise unacceptable authentication.
- `404`: resource not found or not owned by the current user (ownership is intentionally not disclosed).
- `409`: duplicate repository or conflicting repository data.
- `422`: request/schema validation error.
- `503`: scan could not be queued when enqueueing fails.

Treat this document as a snapshot. Update it when route contracts change. The generated OpenAPI schema is the runtime reference.
