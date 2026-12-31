from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    """Read from environment variables. The defaults match compose.yaml for local work."""

    database_url: str = "postgresql+psycopg://plansense:plansense@127.0.0.1:5432/plansense"
    redis_url: str = "redis://127.0.0.1:6379/0"
    qdrant_url: str = "http://127.0.0.1:6333"
    upload_dir: Path = Path("uploads")
    max_upload_mb: int = 20


@lru_cache
def get_settings() -> Settings:
    return Settings()
