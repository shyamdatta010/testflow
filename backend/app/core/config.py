"""Typed application settings loaded from environment variables / .env."""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path

from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

PROJECT_ROOT_ENV = Path(__file__).resolve().parents[3] / ".env"


class Settings(BaseSettings):
    """Runtime settings for TestFlow backend (never commit real secrets)."""

    model_config = SettingsConfigDict(
        env_file=(".env", str(PROJECT_ROOT_ENV)),
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
    )

    app_name: str = "TestFlow"
    app_env: str = "development"
    app_debug: bool = True
    app_version: str = "1.0.0"

    log_format: str = "text"
    log_file: str | None = None

    secret_key: str = "dev-only-change-before-production"
    jwt_algorithm: str = "HS256"
    access_token_expire_minutes: int = 30
    refresh_token_expire_days: int = 7
    cookie_secure: bool = False
    cors_origins: str = "http://localhost:5173"

    database_url: str = (
        "postgresql+asyncpg://testflow:testflow_local_dev@localhost:5432/testflow_db"
    )

    allow_local_targets: bool = True
    max_run_timeout_seconds: int = 120
    max_step_timeout_seconds: int = 30
    max_concurrent_runs: int = 2
    artifact_storage_dir: str = "./storage"
    playwright_headless: bool = True

    scheduler_enabled: bool = True
    scheduler_poll_seconds: int = 30
    max_schedules_per_project: int = 50

    gemini_api_key: str | None = None
    gemini_model: str = "gemini-helium"
    ai_rate_limit_requests: int = 10
    ai_rate_limit_window_seconds: int = 60
    ai_request_timeout_seconds: int = 45
    auth_rate_limit_requests: int = 30
    auth_rate_limit_window_seconds: int = 60
    api_exec_rate_limit_requests: int = 60
    api_exec_rate_limit_window_seconds: int = 60

    @field_validator("cors_origins")
    @classmethod
    def normalize_cors(cls, value: str) -> str:
        return value.strip()

    @field_validator("log_format")
    @classmethod
    def normalize_log_format(cls, value: str) -> str:
        normalized = value.strip().lower()
        return normalized if normalized in {"text", "json"} else "text"

    @property
    def cors_origin_list(self) -> list[str]:
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]

    @property
    def ai_configured(self) -> bool:
        return bool(self.gemini_api_key and "replace-with" not in self.gemini_api_key.lower())


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Return cached settings instance."""
    return Settings()
