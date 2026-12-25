"""Application configuration with safe loopback defaults."""

from __future__ import annotations

import secrets
from pathlib import Path

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

APP_BUNDLE_ID = "local.creatorstudio.app"


def default_data_dir() -> Path:
    return Path.home() / "Library" / "Application Support" / APP_BUNDLE_ID


def default_cache_dir() -> Path:
    return Path.home() / "Library" / "Caches" / APP_BUNDLE_ID


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="STUDIO_", extra="ignore")

    host: str = "127.0.0.1"
    port: int = 8765
    session_token: str = Field(default_factory=lambda: secrets.token_urlsafe(32))
    data_dir: Path = Field(default_factory=default_data_dir)
    cache_dir: Path = Field(default_factory=default_cache_dir)
    allowed_origins: list[str] = Field(
        default_factory=lambda: ["http://127.0.0.1:8765", "http://localhost:8765"]
    )
    min_free_disk_gb: float = 5.0
    max_job_timeout_s: int = 600
    worker_mode: str = "mflux"  # "mflux" or "mock" (development/testing only)
    agent_mode: str = "rule"  # "rule" or "mlx" (Qwen3-4B planner + Qwen2.5-VL-7B reviewer)

    @property
    def db_path(self) -> Path:
        return self.data_dir / "studio.sqlite"

    @property
    def assets_dir(self) -> Path:
        return self.data_dir / "assets"

    def ensure_dirs(self) -> None:
        self.data_dir.mkdir(parents=True, exist_ok=True)
        self.assets_dir.mkdir(parents=True, exist_ok=True)
        self.cache_dir.mkdir(parents=True, exist_ok=True)
