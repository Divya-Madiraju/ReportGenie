"""Application settings powered by Pydantic v2."""

from __future__ import annotations

import os
from functools import lru_cache
from pathlib import Path
from typing import List

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

BACKEND_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_STORAGE_DIR = BACKEND_ROOT / "storage"
DEFAULT_SQLITE_PATH = BACKEND_ROOT / "reportgenie.db"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    APP_NAME: str = "ReportGenie"
    APP_VERSION: str = "1.0.0"
    ENVIRONMENT: str = "development"
    DEBUG: bool = False
    API_V1_PREFIX: str = "/api/v1"

    DATABASE_URL: str = Field(
        default_factory=lambda: os.getenv(
            "DATABASE_URL",
            f"sqlite:///{DEFAULT_SQLITE_PATH.as_posix()}",
        )
    )
    REDIS_URL: str = "redis://localhost:6379/0"

    SECRET_KEY: str = Field(
        default_factory=lambda: os.getenv(
            "SECRET_KEY",
            "reportgenie-dev-jwt-secret-key-change-in-production-2026",
        )
    )
    ENCRYPTION_KEY: str = Field(
        default_factory=lambda: os.getenv("ENCRYPTION_KEY", "")
    )
    JWT_ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 120
    REFRESH_TOKEN_EXPIRE_DAYS: int = 7

    CORS_ORIGINS: List[str] = [
        "http://localhost:5173",
        "http://127.0.0.1:5173",
        "http://localhost:4173",
        "http://localhost:3000",
    ]

    STORAGE_DIR: str = str(DEFAULT_STORAGE_DIR)
    MAX_UPLOAD_SIZE_MB: int = 50
    ALLOWED_UPLOAD_EXTENSIONS: List[str] = [".csv", ".xlsx", ".xls", ".json", ".xml", ".parquet", ".txt"]

    SMTP_HOST: str = ""
    SMTP_PORT: int = 587
    SMTP_USERNAME: str = ""
    SMTP_PASSWORD: str = ""
    SMTP_FROM_EMAIL: str = "noreply@reportgenie.local"
    SMTP_USE_TLS: bool = True

    RATE_LIMIT_REQUESTS_PER_MINUTE: int = 240
    SCHEDULER_ENABLED: bool = False
    SCHEDULER_POLL_SECONDS: int = 30
    DEFAULT_PAGE_SIZE: int = 25
    MAX_PAGE_SIZE: int = 500
    SEED_DEMO_DATA: bool = True

    @property
    def storage_path(self) -> Path:
        p = Path(self.STORAGE_DIR)
        p.mkdir(parents=True, exist_ok=True)
        (p / "uploads").mkdir(parents=True, exist_ok=True)
        (p / "exports").mkdir(parents=True, exist_ok=True)
        (p / "datasets").mkdir(parents=True, exist_ok=True)
        return p


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
