# SENTINEL

SENTINEL is an AI-assisted code review and security scanning platform. Its intended workflow is to connect a source repository, run isolated security scanners, normalize findings, explain risks, and present actionable reports.

> Current status: the backend foundations (authentication, repository metadata CRUD, scan records/queue lifecycle, findings read APIs, and an isolated Bandit/Gitleaks scan pipeline) are implemented. Scans work for public GitHub repositories. The web interface covers sign-in, repositories, scans, findings, and a live Dashboard. Private repositories, AI analysis, and reports are not yet implemented. See [`docs/PROJECT_STATUS.md`](docs/PROJECT_STATUS.md).

## Stack

- **Backend:** Python, FastAPI, SQLAlchemy, Alembic, PostgreSQL, JWT, Argon2, Celery, Redis
- **Frontend:** React, TypeScript, Vite, Tailwind CSS v4, TanStack Query, Axios, React Router, Recharts
- **Planned scanner tools:** Bandit, Gitleaks, Semgrep, Trivy
- **Planned isolation:** disposable Docker containers with strict resource and network restrictions

## Repository layout

```text
Sentinel-main/
├── backend/
│   ├── app/
│   │   ├── api/v1/       # FastAPI routes
│   │   ├── core/         # Settings, JWT, password hashing
│   │   ├── db/           # SQLAlchemy engine/session
│   │   ├── models/       # SQLAlchemy models
│   │   ├── schemas/      # Pydantic API schemas
│   │   ├── services/     # Business logic
│   │   └── workers/      # Celery app and tasks
│   ├── alembic/          # Database migrations
│   └── tests/            # Backend tests
├── frontend/
│   └── src/
│       ├── components/
│       ├── layouts/
│       ├── lib/
│       ├── pages/
│       └── services/
├── docs/
├── docker-compose.yml
├── .env.example
└── CLAUDE.md
```

## Local setup

1. Install Python 3.11+ (the existing environment has used Python 3.11/3.13) and Node.js compatible with the Vite version in `frontend/package.json`.
2. Copy `.env.example` to `.env` in the repository root and generate a unique `SECRET_KEY`. Never commit `.env`.
3. Start infrastructure:

   ```powershell
   docker compose up -d postgres redis
   ```

4. Backend:

   ```powershell
   cd backend
   python -m venv venv
   .\venv\Scripts\Activate.ps1
   pip install -r requirements.txt
   alembic upgrade head
   uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
   ```

5. Frontend in a second terminal:

   ```powershell
   cd frontend
   npm install
   npm run dev
   ```

6. Open `http://localhost:5173` and API docs at `http://127.0.0.1:8000/docs`.

The test fixture uses a separate PostgreSQL database named `sentinel_test_db`. Create it once if missing:

```powershell
docker exec sentinel_postgres psql -U sentinel_user -d postgres -c "CREATE DATABASE sentinel_test_db OWNER sentinel_user;"
```

Run backend tests from `backend/`:

```powershell
python -m pytest tests/ -v
```

See [`docs/DEVELOPMENT.md`](docs/DEVELOPMENT.md) for environment details and troubleshooting. See [`CLAUDE.md`](CLAUDE.md) for mandatory AI coding-agent instructions.
