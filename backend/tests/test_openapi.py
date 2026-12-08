"""The committed OpenAPI document (src/api/openapi.json) matches the API. Regenerate with `npm run api:types`."""

from __future__ import annotations

from app.openapi import render
from app.settings import REPO_ROOT


def test_committed_openapi_is_current() -> None:
    committed = (REPO_ROOT / "src" / "api" / "openapi.json").read_text(encoding="utf-8")
    assert committed == render(), "src/api/openapi.json is out of date: run `npm run api:types`"
