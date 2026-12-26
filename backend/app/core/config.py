"""
Application configuration via Pydantic Settings.
All values are read from environment variables or .env file.
"""
from functools import lru_cache
from typing import List

from pydantic import AnyHttpUrl, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=(".env", "backend/.env", "../backend/.env"),
        env_file_encoding="utf-8",
        case_sensitive=True,
        extra="ignore",
    )

    # ── App ───────────────────────────────────────────────────────────────────
    ENVIRONMENT: str = "development"
    PROJECT_NAME: str = "HealthMate AI"

    # ── Database ──────────────────────────────────────────────────────────────
    DATABASE_URL: str = "postgresql://healthmate:healthmate_secret@localhost:5432/healthmate"

    # ── Auth ──────────────────────────────────────────────────────────────────
    SECRET_KEY: str = "healthmate_super_secret_key_change_in_production_123456"
    ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 60

    # ── CORS ──────────────────────────────────────────────────────────────────
    CORS_ORIGINS: List[str] = ["http://localhost:5173", "http://localhost:3000"]

    @field_validator("CORS_ORIGINS", mode="before")
    @classmethod
    def assemble_cors_origins(cls, v):
        if isinstance(v, str):
            import json
            return json.loads(v)
        return v

    # ── AI / OpenRouter / OpenAI ───────────────────────────────────────────────
    OPENROUTER_API_KEY: str = ""
    OPENROUTER_BASE_URL: str = "https://openrouter.ai/api/v1"
    OPENROUTER_MODEL: str = "openai/gpt-4o-mini"
    OPENROUTER_SITE_URL: str = "http://localhost:5173"
    OPENROUTER_APP_NAME: str = "HealthMate AI"

    OPENAI_API_KEY: str = ""
    OPENAI_MODEL: str = "gpt-4o-mini"
    LANGCHAIN_API_KEY: str = ""
    LANGCHAIN_TRACING_V2: bool = False
    LANGCHAIN_PROJECT: str = "healthmate-ai"

    @property
    def effective_ai_api_key(self) -> str:
        return self.OPENROUTER_API_KEY or self.OPENAI_API_KEY

    @property
    def effective_ai_model(self) -> str:
        if self.OPENROUTER_API_KEY:
            return self.OPENROUTER_MODEL
        return self.OPENAI_MODEL

    @property
    def effective_ai_base_url(self) -> str | None:
        if self.OPENROUTER_API_KEY:
            return self.OPENROUTER_BASE_URL
        return None

    @property
    def effective_ai_headers(self) -> dict | None:
        if self.OPENROUTER_API_KEY:
            return {
                "HTTP-Referer": self.OPENROUTER_SITE_URL,
                "X-Title": self.OPENROUTER_APP_NAME,
            }
        return None

    # ── Swiggy MCP ────────────────────────────────────────────────────────────
    SWIGGY_MCP_URL: str = "https://mcp.swiggy.com/food"
    SWIGGY_REDIRECT_URI: str = "http://localhost:8000/api/v1/swiggy/auth/callback"


@lru_cache()
def get_settings() -> Settings:
    return Settings()


settings: Settings = get_settings()
