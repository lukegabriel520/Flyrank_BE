from functools import lru_cache

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    database_url: str = "postgresql+asyncpg://tugma:tugma@localhost:5432/tugma"
    ai_provider: str = "gemini"
    gemini_api_key: str | None = None
    vision_model: str = "gemini-3.6-flash"
    embedding_model: str = "gemini-embedding-001"
    embedding_dimension: int = 768
    ai_call_budget: int = 1_000
    ai_token_budget: int = 1_000_000
    image_max_bytes: int = 10 * 1024 * 1024
    image_fetch_timeout_seconds: float = 10
    worker_poll_seconds: float = 2
    job_max_attempts: int = Field(default=5, ge=1)


@lru_cache
def get_settings() -> Settings:
    return Settings()
