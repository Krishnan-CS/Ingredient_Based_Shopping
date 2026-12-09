"""Settings, read from environment variables (see .env.example)."""

from __future__ import annotations

import os
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]

DEFAULT_ASK_MODEL = "qwen3:8b"
"""Chosen by the evaluation (python -m app.ask.eval); see the README."""


@dataclass(frozen=True)
class Settings:
    database_url: str
    """Connection used by the API (role ibs_api)."""
    loader_database_url: str
    """Connection used by migrations and catalog loading (role ibs_loader / owner)."""
    log_level: str
    data_dir: Path
    ask_enabled: bool = False
    """AI search on the Ask page. Off unless a model service is running."""
    ollama_url: str = "http://ollama:11434"
    ask_model: str = DEFAULT_ASK_MODEL


def _env(name: str, default: str) -> str:
    value = os.environ.get(name)
    return value if value else default


@lru_cache
def get_settings() -> Settings:
    local = "postgresql+psycopg://ibs:ibs@localhost:5432/ibs"
    loader = _env("LOADER_DATABASE_URL", local)
    return Settings(
        database_url=_env("DATABASE_URL", loader),
        loader_database_url=loader,
        log_level=_env("API_LOG_LEVEL", "info"),
        data_dir=Path(_env("DATA_DIR", str(REPO_ROOT / "src" / "data"))),
        ask_enabled=_env("ASK_ENABLED", "false").strip().lower() in ("1", "true", "yes", "on"),
        ollama_url=_env("OLLAMA_URL", "http://ollama:11434").rstrip("/"),
        ask_model=_env("ASK_MODEL", DEFAULT_ASK_MODEL),
    )
