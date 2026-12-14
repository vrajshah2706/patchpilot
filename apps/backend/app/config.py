"""
Configuration module for the PatchPilot backend application.
- This module defines the Settings class, which encapsulates 
the configuration settings for the application.
"""

from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

# Path to the root directory of the project
ROOT_DIR = Path(__file__).resolve().parents[3]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=ROOT_DIR / ".env",
        extra="ignore",
    )

    # Database setting/type definitions
    postgres_user: str
    postgres_password: str
    postgres_db: str
    postgres_host: str = "localhost"
    postgres_port: int = 5432

    redis_url: str = "redis://localhost:6379/0"

    debug: bool = False  # for SQLAlchemy echo logging and other debug settings

    # database_url property to construct the database connection URL
    @property
    def database_url(self) -> str:
        return (
            f"postgresql+psycopg://{self.postgres_user}:{self.postgres_password}"
            f"@{self.postgres_host}:{self.postgres_port}/{self.postgres_db}"
        )


# lru_cache decorator to cache the settings instance for performance optimisation
@lru_cache
def get_settings() -> Settings:
    return Settings()
