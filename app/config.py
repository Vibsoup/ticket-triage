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

    # Optional: enables AI triage with Claude
    anthropic_api_key: SecretStr | None = None
    anthropic_model: str = "claude-haiku-5-5"

    # Optional free alternative: Google Gemini (used only when no Anthropic key is set)
    gemini_api_key: SecretStr | None = None
    gemini_model: str = "gemini-3.5-flash-lite"
    gemini_min_interval_seconds: float = 6.5  # free tier ~10 requests/min

    # Simple per-IP rate limit for write + AI endpoints
    rate_limit_per_minute: int = 60

    @field_validator("app_api_key", "anthropic_api_key", "gemini_api_key", mode="before")
    @classmethod
    def _blank_means_unset(cls, v):
        if v is None or (isinstance(v, str) and v.strip() == ""):
            return None
        return v

    @property
    def cors_origin_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]

    @property
    def is_production(self) -> bool:
        return self.environment.lower() == "production"

    @property
    def ai_enabled(self) -> bool:
        return self.anthropic_api_key is not None or self.gemini_api_key is not None

    @property
    def ai_label(self) -> str:
        if self.anthropic_api_key is not None:
            return f"Claude ({self.anthropic_model})"
        return f"Gemini ({self.gemini_model})"


@lru_cache
def get_settings() -> Settings:
    return Settings()
