from functools import lru_cache

from pydantic import model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    app_env: str = "development"
    mongodb_uri: str = "mongodb://127.0.0.1:27017"
    mongodb_db: str = "documind"
    upload_root: str = "./private_uploads"

    jwt_secret: str = "dev-only-insecure-secret"
    jwt_access_minutes: int = 15
    refresh_token_days: int = 7
    invitation_days: int = 7
    cors_origins: str = "http://localhost:3000"

    max_upload_bytes: int = 20 * 1024 * 1024
    max_active_chunks: int = 2000
    max_workspace_members: int = 20

    # "fake" = deterministic offline provider for demos and end-to-end tests; refused in production.
    ai_provider: str = "openrouter"
    openrouter_api_key: str = ""
    openrouter_base_url: str = "https://openrouter.ai/api/v1"
    ai_default_model: str = "openai/gpt-4.1-mini"
    ai_agent_model: str = "openai/gpt-4.1-mini"
    embedding_model: str = "openai/text-embedding-3-small"
    embedding_dimensions: int = 1536
    ai_max_tokens: int = 2048
    ai_temperature: float = 0.2
    ai_max_agent_steps: int = 5
    ai_max_tool_calls: int = 8
    ai_timeout: int = 60
    embedding_batch_size: int = 32
    ai_daily_request_limit: int = 30

    @property
    def cors_origin_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]

    @model_validator(mode="after")
    def _strong_secret_outside_dev(self) -> "Settings":
        if self.app_env == "production" and len(self.jwt_secret) < 32:
            raise ValueError("JWT_SECRET must be at least 32 characters in production")
        if self.app_env == "production" and self.ai_provider != "openrouter":
            raise ValueError("AI_PROVIDER must be openrouter in production")
        return self


@lru_cache
def get_settings() -> Settings:
    return Settings()
