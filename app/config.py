from pydantic_settings import BaseSettings
from functools import lru_cache


class Settings(BaseSettings):
    """Application settings loaded from environment variables."""

    # Database
    database_url: str = "postgresql+asyncpg://localhost:5432/news_api"

    # OpenAI
    openai_api_key: str = ""

    # App settings
    env: str = "development"
    log_level: str = "INFO"
    debug: bool = False

    # Scraping settings
    fetch_interval_minutes: int = 15
    max_articles_per_fetch: int = 100

    # API settings
    api_prefix: str = "/api"

    class Config:
        env_file = ".env"
        env_file_encoding = "utf-8"


@lru_cache
def get_settings() -> Settings:
    """Get cached settings instance."""
    return Settings()
