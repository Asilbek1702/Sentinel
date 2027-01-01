# Development and verification

## Local environment

Primary known development setup:

- Windows 11 + PowerShell
- Python 3.11+ (a Python 3.13 environment was also present in the supplied archive's bytecode metadata; use the project's active venv and verify compatibility)
- Docker Desktop
- PostgreSQL 17 container, host port `5433`
- Redis 7 container, host port `6379`
- Backend: `127.0.0.1:8000`
- Frontend: `localhost:5173`

## Environment variables

The backend settings module resolves `.env` at the repository root (`Sentinel-main/.env`). Copy `.env.example` to `.env` and set strong local values.

Generate a random signing key in PowerShell without printing an existing secret:

```powershell
python -c "import secrets; print(secrets.token_urlsafe(64))"
```

Do not commit `.env`. Do not paste the contents of `.env` into chat, issue trackers, or logs.

## Infrastructure

From the repository root:

```powershell
docker compose up -d postgres redis
docker ps
```

Check PostgreSQL:

```powershell
Test-NetConnection 127.0.0.1 -Port 5433
docker exec sentinel_postgres pg_isready -U sentinel_user -d sentinel_db
```

Check Redis:

```powershell
docker exec sentinel_redis redis-cli ping
```

Expected Redis response: `PONG`.

If a container is stopped:

```powershell
docker start sentinel_postgres
docker start sentinel_redis
```

## Backend

```powershell
cd backend
.\venv\Scripts\Activate.ps1
pip install -r requirements.txt
alembic current
alembic upgrade head
uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

The backend reads its `.env` from the repository root, not from `backend/`.

## Celery worker

In another PowerShell window:

```powershell
cd backend
.\venv\Scripts\Activate.ps1
celery -A app.workers.celery_app:celery_app worker --loglevel=info --pool=solo
```

The `solo` pool is used for the known Windows development setup. The worker needs Docker, internet access, and two local images. Build them from `backend/`, and again after any change in their directories:

```powershell
docker build --platform linux/amd64 -t sentinel-scanner:bandit-1.9.4-gitleaks-8.30.1 scanner-image
```

```powershell
docker build --platform linux/amd64 -t sentinel-checkout:1 checkout-image
```

Scans download the public GitHub repository. To scan a local directory instead, for example without internet access, set an absolute path in the root `.env` and restart the worker:

```env
SCANNER_FIXTURE_DIR=C:/path/to/test-project
```

## Frontend

In another PowerShell window:

```powershell
cd frontend
npm install
npm run dev
```

Checks:

```powershell
npm run lint
npm run build
```

Vite forwards `/api` to `http://127.0.0.1:8000`. Set the environment variable `API_PROXY_TARGET` to use another address. `VITE_API_URL` is no longer used and can be removed from `frontend/.env.local`.

## Tests

The pytest fixture in `backend/tests/conftest.py` connects to a separate DB called `sentinel_test_db`, creates model tables for the test session, and drops them at teardown. It does not use Alembic migrations to build the test schema.

Create the test database if needed (run once):

```powershell
docker exec sentinel_postgres psql -U sentinel_user -d postgres -c "CREATE DATABASE sentinel_test_db OWNER sentinel_user;"
```

Run tests:

```powershell
cd backend
.\venv\Scripts\Activate.ps1
python -m pytest tests/test_auth.py -v
python -m pytest tests/test_repositories.py -v
python -m pytest tests/test_scans.py -v
python -m pytest tests/test_findings.py -v
python -m pytest tests/ -v
python -m compileall app tests
```

Scanner unit tests need neither PostgreSQL nor Docker (settings still require the root `.env`):

```powershell
python -m pytest tests/scanners -v
```

Docker tests run real containers and are skipped by default. Build both images first (see "Celery worker"). Set `SENTINEL_NETWORK_TESTS` to `1` as well to include the tests that contact GitHub.

```powershell
$env:SENTINEL_DOCKER_TESTS = "1"; python -m pytest tests/docker -v; Remove-Item Env:SENTINEL_DOCKER_TESTS
```

Creating symbolic links on Windows requires Developer Mode or administrator rights; otherwise those staging tests are skipped. The junction test always runs on Windows.

Do not run two pytest processes that use the database at the same time: they share `sentinel_test_db`, and each drops its tables at the end.

Last verified baseline (2027-01-01): 288 passed and 3 platform-dependent tests skipped, plus 19 Docker tests passed separately. Re-run locally; never rely only on this historical report.

A Starlette deprecation warning about using `httpx` with `starlette.testclient` has been observed. It did not fail tests. Do not change framework dependency versions without checking compatibility and rerunning the complete suite.

## API verification

- Swagger UI: `http://127.0.0.1:8000/docs`
- Root: `http://127.0.0.1:8000/`
- Health: `http://127.0.0.1:8000/health`
- DB health: `http://127.0.0.1:8000/health/db`
- Redis health: `http://127.0.0.1:8000/health/redis`

## Troubleshooting

### PostgreSQL connection timeout

1. `docker ps -a`
2. `docker start sentinel_postgres`
3. `Test-NetConnection 127.0.0.1 -Port 5433`
4. `docker exec sentinel_postgres pg_isready -U sentinel_user -d sentinel_db`
5. Verify root `.env` has `POSTGRES_HOST=127.0.0.1` and `POSTGRES_PORT=5433`.

Do not point tests at `sentinel_db`; test fixture explicitly targets `sentinel_test_db`.

### Redis unavailable

Check `docker ps`, start `sentinel_redis`, then run `docker exec sentinel_redis redis-cli ping`. Confirm `REDIS_URL=redis://localhost:6379/0`.

### Test returns 401 vs 403

Current HTTPBearer dependency returns `401` when bearer credentials are missing or invalid. Tests should assert the actual intended authentication contract (`401`), not weaken or alter auth code just to match a stale expectation.

### Alembic state mismatch

Run `alembic current` and `alembic heads` from `backend/`. Do not manually update `alembic_version` or edit applied migrations to force a match. Inspect migration history and database state first.
