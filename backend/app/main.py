"""FastAPI application.

uvicorn app.main:app --reload
"""

from __future__ import annotations

import logging

from fastapi import FastAPI
from sqlalchemy import Engine

from app.api import catalog, errors, health, profiles
from app.db.engine import api_engine
from app.settings import get_settings

API_PREFIX = "/api/v1"


def create_app(engine: Engine | None = None) -> FastAPI:
    logging.basicConfig(level=get_settings().log_level.upper(), format="%(levelname)s %(name)s: %(message)s")
    app = FastAPI(
        title="Ingredient-Based Shopping API",
        version="1.0.0",
        description="Catalog search by ingredients, product details, vocabulary, and anonymous preference profiles.",
        openapi_url=f"{API_PREFIX}/openapi.json",
        docs_url=f"{API_PREFIX}/docs",
        redoc_url=None,
    )
    app.state.engine = engine if engine is not None else api_engine()
    errors.install(app)
    app.include_router(health.router, prefix=API_PREFIX, tags=["health"])
    app.include_router(catalog.router, prefix=API_PREFIX, tags=["catalog"])
    app.include_router(profiles.router, prefix=API_PREFIX, tags=["profiles"])
    return app


def __getattr__(name: str) -> FastAPI:
    # `uvicorn app.main:app` creates the app lazily, so importing this module never connects to a database.
    if name == "app":
        return create_app()
    raise AttributeError(name)
