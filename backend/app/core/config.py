"""Application configuration loaded from environment variables.

Centralising config in one Settings object keeps the rest of the app free
of os.getenv calls and makes the surface easy to test.
"""
from __future__ import annotations

from functools import lru_cache
from typing import List

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        case_sensitive=False,
        extra="ignore",
    )

    environment: str = Field(default="development")
    log_level: str = Field(default="INFO")

    # SQLite default for local dev; override in production with Postgres URL.
    database_url: str = Field(default="sqlite:///./expenses.db")

    # CORS_ORIGINS=* or comma-separated list (e.g. "https://app.example.com,https://staging.example.com")
    cors_origins_raw: str = Field(default="*", alias="CORS_ORIGINS")

    @property
    def cors_origins(self) -> List[str]:
        if self.cors_origins_raw.strip() == "*":
            return ["*"]
        return [o.strip() for o in self.cors_origins_raw.split(",") if o.strip()]


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
