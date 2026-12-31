from functools import lru_cache
from pathlib import Path
from typing import Self
from urllib.parse import urlsplit

from pydantic import SecretStr, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

# Everybody can read this in the repository, so it protects nothing on a real server.
LOCAL_JWT_SECRET = "only-for-your-own-computer-never-for-a-server"


class Settings(BaseSettings):
    """Read from environment variables. The defaults match compose.yaml for local work."""

    model_config = SettingsConfigDict(env_ignore_empty=True)

    database_url: str = "postgresql+psycopg://plansense:plansense@127.0.0.1:5432/plansense"
    redis_url: str = "redis://127.0.0.1:6379/0"
    qdrant_url: str = "http://127.0.0.1:6333"
    upload_dir: Path = Path("uploads")
    max_upload_mb: int = 20

    # The address people type in the browser. Links in emails and invites start with it.
    app_url: str = "http://localhost:5173"
    jwt_secret: SecretStr = SecretStr(LOCAL_JWT_SECRET)
    smtp_host: str = "127.0.0.1"
    smtp_port: int = 1025
    mail_from: str = "PlanSense <no-reply@example.com>"

    @property
    def is_local(self) -> bool:
        return urlsplit(self.app_url).hostname in ("localhost", "127.0.0.1")

    @model_validator(mode="after")
    def _a_real_server_must_be_safe(self) -> Self:
        """Stop at the start, instead of running online with a secret that everybody knows."""
        if self.is_local:
            return self
        secret = self.jwt_secret.get_secret_value()
        if secret == LOCAL_JWT_SECRET or len(secret) < 32:
            raise ValueError("Set JWT_SECRET to a random text of 32 characters or more.")
        if not self.app_url.startswith("https://"):
            raise ValueError("APP_URL must start with https:// on a real server.")
        return self


@lru_cache
def get_settings() -> Settings:
    return Settings()
