"""Engines. The API connects as ibs_api; migrations and loading connect as the catalog owner."""

from __future__ import annotations

from functools import lru_cache

from sqlalchemy import Engine, create_engine

from app.settings import get_settings


def make_engine(url: str) -> Engine:
    return create_engine(url, pool_pre_ping=True)


@lru_cache
def api_engine() -> Engine:
    return make_engine(get_settings().database_url)


@lru_cache
def loader_engine() -> Engine:
    return make_engine(get_settings().loader_database_url)
