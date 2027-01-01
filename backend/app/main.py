from fastapi import FastAPI, HTTPException
from redis import Redis
from sqlalchemy.exc import SQLAlchemyError
from app.api.v1.repositories import router as repositories_router

from app.core.config import settings
from app.db.session import check_database_connection
from fastapi.middleware.cors import CORSMiddleware
from app.api.v1.auth import router as auth_router
from app.api.v1 import scans
from app.api.v1.dashboard import router as dashboard_router
from app.api.v1.session import router as session_router
from app.api.v1.findings import router as findings_router

app = FastAPI(
    title=settings.APP_NAME,
    version=settings.APP_VERSION,
    description="AI Code Review & Security Scanner",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",
        "http://127.0.0.1:5173",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(
    repositories_router,
    prefix="/api/v1",
)

app.include_router(
    auth_router,
    prefix="/api/v1",
)

app.include_router(
    scans.router,
    prefix="/api/v1",
)

app.include_router(
    findings_router,
    prefix="/api/v1",
)

app.include_router(
    session_router,
    prefix="/api/v1",
)

app.include_router(
    dashboard_router,
    prefix="/api/v1",
)

@app.get("/")
def root():
    return {
        "name": settings.APP_NAME,
        "version": settings.APP_VERSION,
        "status": "running",
    }


@app.get("/health")
def health_check():
    return {"status": "healthy"}


@app.get("/health/db")
def database_health():
    try:
        check_database_connection()
        return {"status": "healthy", "service": "postgresql"}
    except SQLAlchemyError:
        raise HTTPException(
            status_code=503,
            detail="Database connection failed",
        )


@app.get("/health/redis")
def redis_health():
    try:
        redis_client = Redis.from_url(
            settings.REDIS_URL,
            socket_connect_timeout=3,
        )
        redis_client.ping()
        redis_client.close()

        return {"status": "healthy", "service": "redis"}
    except Exception:
        raise HTTPException(
            status_code=503,
            detail="Redis connection failed",
        )
