
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

ROOT_DIR = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    APP_NAME: str = "SENTINEL"
    APP_VERSION: str = "0.1.0"
    DEBUG: bool = True

    POSTGRES_DB: str = "sentinel_db"
    POSTGRES_USER: str = "sentinel_user"
    POSTGRES_PASSWORD: str
    POSTGRES_HOST: str = "127.0.0.1"
    POSTGRES_PORT: int = 5433

    REDIS_URL: str = "redis://localhost:6379/0"

    REFRESH_TOKEN_EXPIRE_DAYS: int = 7

    SECRET_KEY: str
    JWT_ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 30

    model_config = SettingsConfigDict(
        env_file=ROOT_DIR.parent / ".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )


settings = Settings()
