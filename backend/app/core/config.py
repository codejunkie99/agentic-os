"""Application configuration using pydantic-settings."""

from typing import Optional

from pydantic_settings import BaseSettings
from pydantic import Field


class Settings(BaseSettings):
    """Application settings loaded from environment variables."""

    # App
    APP_NAME: str = "Agentic OS"
    DEBUG: bool = False
    SECRET_KEY: str = "dev-secret-key-change-in-production"
    FRONTEND_URL: str = "http://localhost:3000"
    WEBHOOK_BASE_URL: str = "https://your-ngrok-url.ngrok.io"

    # Database
    DATABASE_URL: str = "postgresql+asyncpg://agentic:agentic@localhost:5432/agentic_os"

    # Redis
    REDIS_URL: str = "redis://localhost:6379/0"

    # LLM
    LITELLM_API_KEY: Optional[str] = None
    ANTHROPIC_API_KEY: Optional[str] = None
    DEFAULT_MODEL: str = "gpt-4o-mini"
    COMPLEX_MODEL: str = "claude-sonnet"

    # Connectors
    LINEAR_CLIENT_ID: Optional[str] = None
    LINEAR_CLIENT_SECRET: Optional[str] = None
    GITHUB_CLIENT_ID: Optional[str] = None
    GITHUB_CLIENT_SECRET: Optional[str] = None
    SLACK_BOT_TOKEN: Optional[str] = None
    SLACK_CLIENT_ID: Optional[str] = None
    SLACK_CLIENT_SECRET: Optional[str] = None

    # Drift detection
    DRIFT_CONFIDENCE_THRESHOLD: float = 0.70
    ALERT_PRECISION_TARGET: float = 0.95
    ABSTENTION_RATE_TARGET: float = 0.30

    # Embedding
    EMBEDDING_MODEL: str = "text-embedding-3-small"
    EMBEDDING_DIMENSION: int = 1536

    class Config:
        env_file = ".env"
        env_file_encoding = "utf-8"


settings = Settings()
