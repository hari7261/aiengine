from functools import lru_cache
from pathlib import Path

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    app_name: str = "AI Accounting Assistant"
    environment: str = "local"
    database_url: str = "postgresql+asyncpg://accounting:accounting@localhost:5432/accounting"
    redis_url: str = "redis://localhost:6379/0"
    gemini_api_key: str | None = None
    gemini_model: str = "gemini-1.5-flash"
    telegram_bot_token: str | None = None
    storage_dir: Path = Path("storage")
    queue_name: str = "message_jobs"
    idempotency_window_seconds: int = Field(default=300, ge=1)
    worker_max_retries: int = Field(default=3, ge=1)


@lru_cache
def get_settings() -> Settings:
    settings = Settings()
    settings.storage_dir.mkdir(parents=True, exist_ok=True)
    return settings
