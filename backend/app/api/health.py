"""Liveness plus a database check."""

from __future__ import annotations

import logging
from typing import Annotated

from fastapi import APIRouter, Depends
from fastapi.responses import JSONResponse
from sqlalchemy import Engine, text

from app.api.deps import get_engine

router = APIRouter()
log = logging.getLogger("app.api")


@router.get("/health", summary="Service and database health")
def health(engine: Annotated[Engine, Depends(get_engine)]) -> JSONResponse:
    try:
        with engine.connect() as conn:
            conn.execute(text("SELECT 1"))
    except Exception as e:
        log.warning("Health check: database unreachable: %s", type(e).__name__)
        return JSONResponse(
            {"status": "unhealthy", "checks": {"database": "unreachable"}, "failing": ["database"]}, status_code=503
        )
    return JSONResponse({"status": "ok", "checks": {"database": "ok"}, "failing": []})
