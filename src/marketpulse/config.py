"""Application configuration using Pydantic Settings."""

from functools import lru_cache
from pathlib import Path
from typing import List

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Centralized environment-driven configuration."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_env: str = "development"
    log_level: str = "INFO"

    # Database
    database_url: str = "postgresql+psycopg://postgres:postgres@localhost:5432/marketpulse"

    # API
    api_host: str = "0.0.0.0"
    api_port: int = 8000
    api_admin_key: str = "change-me-in-production"
    cors_origins: str = "http://localhost:5173,http://localhost:8501"
    api_base_url: str = "http://localhost:8000"

    # AI Assistant
    ai_provider: str = "offline"
    openrouter_api_key: str = ""
    openrouter_base_url: str = "https://openrouter.ai/api/v1"
    openrouter_model: str = "openai/gpt-4o-mini"

    # Optional Voice
    voice_enabled: bool = False
    whisper_model: str = "base"
    kokoro_voice: str = "af_heart"

    # Paths
    project_root: Path = Path(__file__).resolve().parents[2]

    @property
    def cors_origin_list(self) -> List[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]

    @property
    def raw_data_dir(self) -> Path:
        return self.project_root / "data" / "raw"

    @property
    def processed_data_dir(self) -> Path:
        return self.project_root / "data" / "processed"


@lru_cache
def get_settings() -> Settings:
    return Settings()
