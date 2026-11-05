"""Typed application settings loaded from environment or a local .env file."""

from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_prefix="IDP_",
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    env: str = "local"
    database_url: str = "postgresql://idp@localhost:5432/idp?sslmode=disable"
    artifact_root: Path = Path(".data/artifacts")
    fixture_root: Path = Path("fixtures")
    model_provider: Literal["fixture", "ollama"] = "fixture"
    ollama_base_url: str = "http://localhost:11434"
    ollama_model: str = "qwen3.5:4b-mlx"
    log_level: str = "INFO"
    max_upload_bytes: int = 50 * 1024 * 1024


@lru_cache
def get_settings() -> Settings:
    return Settings()
