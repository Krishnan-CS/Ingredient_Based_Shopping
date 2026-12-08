"""Settings, read from environment variables (see .env.example)."""

from __future__ import annotations

import os
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]


@dataclass(frozen=True)
class Settings:
    database_url: str
    """Connection used by the API (role ibs_api)."""
    loader_database_url: str
    """Connection used by migrations and catalog loading (role ibs_loader / owner)."""
    log_level: str
    data_dir: Path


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
    )
