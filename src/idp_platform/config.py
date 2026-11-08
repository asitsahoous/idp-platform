"""Typed application settings loaded from environment or a local .env file."""

import sys
from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic_settings import BaseSettings, SettingsConfigDict


def default_ollama_model() -> str:
    """Pick a local model tag that the current platform can actually run.

    MLX builds are Apple-Silicon only, so they are selected only on macOS.
    Every other platform (Windows, Linux) gets the portable GGUF tag that
    Ollama can run anywhere. Override explicitly with ``IDP_OLLAMA_MODEL``.
    """
    if sys.platform == "darwin":
        return "qwen3.5:4b-mlx"
    return "qwen3.5:4b"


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
    live_model_routing: bool = False
    live_model_routing_document_type: str = "bill_of_lading"
    live_model_routing_baseline_tier: int = 1
    live_model_routing_budget_units: int = 4
    model_provider: Literal["fixture", "ollama"] = "fixture"
    ollama_base_url: str = "http://localhost:11434"
    ollama_model: str = default_ollama_model()
    ollama_structured_model: str | None = None
    ollama_vision_model: str | None = None
    log_level: str = "INFO"
    max_upload_bytes: int = 50 * 1024 * 1024
    oidc_issuer: str = "https://local-idp.test"
    oidc_audience: str = "idp-platform"
    # A production verifier must be configured with exactly one asymmetric
    # trust source. The symmetric option is deliberately test-only.
    oidc_jwks_url: str | None = None
    oidc_public_key_pem: str | None = None
    oidc_test_mode: bool = False
    oidc_hs256_test_key: str | None = None


@lru_cache
def get_settings() -> Settings:
    return Settings()
