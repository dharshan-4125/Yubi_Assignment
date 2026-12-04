"""Environment-based configuration for BondForge."""

from functools import lru_cache
from typing import List
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application settings loaded from environment variables."""

    app_name: str = "BondForge"
    app_version: str = "1.0.0"
    app_env: str = "development"
    debug: bool = False
    log_level: str = "INFO"

    # Database: PostgreSQL in production/Docker, SQLite fallback for local dev
    database_url: str = "sqlite:///./bondforge_local.db"

    # API & Security limits
    api_rate_limit: str = "120/minute"
    max_batch_size: int = 10000
    max_csv_upload_bytes: int = 5 * 1024 * 1024
    cors_origins: List[str] = [
        "http://localhost:5173",
        "http://localhost:3000",
        "http://localhost:8080",
        "http://127.0.0.1:5173",
    ]

    # Market Data
    market_data_stale_minutes: int = 1440
    market_data_mode: str = "offline_sample"

    # Numerical Engine
    decimal_precision: int = 28
    ytm_max_iterations: int = 100
    ytm_tolerance: float = 1e-12
    ytm_min_yield: float = -0.50
    ytm_max_yield: float = 2.00

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Return cached application settings."""
    return Settings()
