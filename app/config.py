"""All configuration comes from environment variables (or a local .env file).

WHY: secrets never live in source code. The repo ships `.env.example` with
placeholder values; the real `.env` is git-ignored. SecretStr stops a key
from being printed by accident in logs or tracebacks.
"""

from functools import lru_cache

from pydantic import SecretStr, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    app_name: str = "Ticket Triage Assistant"
    environment: str = "development"  # development | production
    database_url: str = "sqlite:///./app.db"

    # Comma-separated list, e.g. "http://localhost:8000,https://myapp.onrender.com"
    cors_origins: str = "http://localhost:8000"

    # Optional: if set, write endpoints require header `X-API-Key: <value>`
    app_api_key: SecretStr | None = None

    # Optional: enables the /api/ai endpoint
    anthropic_api_key: SecretStr | None = None
    anthropic_model: str = "claude-haiku-5-5"

    @field_validator("app_api_key", "anthropic_api_key", mode="before")
    @classmethod
    def _blank_means_unset(cls, v):
        if v is None or (isinstance(v, str) and v.strip() == ""):
            return None
        return v

    # Simple per-IP rate limit for write + AI endpoints
    rate_limit_per_minute: int = 60

    @property
    def cors_origin_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]

    @property
    def is_production(self) -> bool:
        return self.environment.lower() == "production"


@lru_cache
def get_settings() -> Settings:
    return Settings()
