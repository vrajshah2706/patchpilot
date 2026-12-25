"""
Configuration module for the PatchPilot backend application.
- This module defines the Settings class, which encapsulates
the configuration settings for the application.
"""

from functools import lru_cache
from pathlib import Path

from pydantic import SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict
from sqlalchemy import URL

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

    # Github App
    github_app_id: int
    github_client_id: str
    github_client_secret: SecretStr
    github_webhook_secret: SecretStr
    github_private_key_path: str

    debug: bool = False  # for SQLAlchemy echo logging and other debug settings

    # Github authorisation 
    secret_key: SecretStr                          # signs session cookies
    base_url: str = "http://localhost:8000"        # used to build the callback URL
    frontend_url: str = "http://localhost:3000"    # where to send the user after login
    cookie_secure: bool = False                    # True in production (HTTPS only)
    session_max_age_seconds: int = 60 * 60 * 24 * 7 # One week 
    
    # database_url property to construct the database connection URL
    @property
    def database_url(self) -> str:
        return URL.create(
            "postgresql+psycopg",
            username=self.postgres_user,
            password=self.postgres_password,
            host=self.postgres_host,
            port=self.postgres_port,
            database=self.postgres_db,
        ).render_as_string(hide_password=False)


# lru_cache decorator to cache the settings instance for performance optimisation
@lru_cache
def get_settings() -> Settings:
    return Settings()
