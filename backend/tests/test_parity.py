"""The API returns the same products as the in-browser engine.

shared/test-vectors/sample-filters.json holds the ids the TypeScript engine returns over the sample
catalog (checked by src/domain/vectors.test.ts); this test checks the API against the same file.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient

CASES = json.loads(
    (Path(__file__).resolve().parents[2] / "shared" / "test-vectors" / "sample-filters.json").read_text("utf-8")
)


@pytest.mark.parametrize("case", CASES, ids=lambda c: f"in={','.join(c['include'])} ex={','.join(c['exclude'])}")
def test_api_matches_browser_engine(client: TestClient, case: dict[str, Any]) -> None:
    params = {"in": ",".join(case["include"]), "ex": ",".join(case["exclude"]), "limit": 100}
    body = client.get("/api/v1/products", params=params).json()
    assert sorted(p["id"] for p in body["items"]) == case["expected"]
    assert body["total"] == len(case["expected"])
