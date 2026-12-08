"""Catalog API: search, paging, detail, vocabulary, errors, health, read-only."""

from __future__ import annotations

import logging
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine

from app.ingest.sample import read_sample
from app.main import create_app

API = "/api/v1"


def all_items(client: TestClient, **params: Any) -> list[dict[str, Any]]:
    items: list[dict[str, Any]] = []
    offset: int | None = 0
    while offset is not None:
        body = client.get(f"{API}/products", params={**params, "limit": 100, "offset": offset}).json()
        items += body["items"]
        offset = body["nextOffset"]
    return items


# --- search --------------------------------------------------------------


def test_no_filters_returns_whole_catalog(client: TestClient) -> None:
    body = client.get(f"{API}/products").json()
    assert body["total"] == 35
    assert body["ignoredTerms"] == []


def test_exclude(client: TestClient) -> None:
    items = all_items(client, ex="palm-oil")
    assert items, "some products have no palm oil"
    assert all("palm-oil" not in p["composition"] for p in items)
    assert len(items) < 35


def test_include_and_exclude(client: TestClient) -> None:
    items = all_items(client, **{"in": "millets", "ex": "added-sugars"})
    for p in items:
        assert "millets" in p["composition"]
        assert "added-sugars" not in p["composition"]


def test_unknown_term_is_ignored_and_reported(client: TestClient) -> None:
    res = client.get(f"{API}/products", params={"ex": "palm-oil,xyz"})
    assert res.status_code == 200
    body = res.json()
    assert body["ignoredTerms"] == ["xyz"]
    assert body["total"] == client.get(f"{API}/products", params={"ex": "palm-oil"}).json()["total"]


def test_paging_and_total(client: TestClient) -> None:
    first = client.get(f"{API}/products", params={"limit": 5}).json()
    assert len(first["items"]) == 5
    assert first["total"] == 35
    assert first["nextOffset"] == 5


def test_last_page(client: TestClient) -> None:
    body = client.get(f"{API}/products", params={"limit": 10, "offset": 35}).json()
    assert body["items"] == []
    assert body["total"] == 35
    assert body["nextOffset"] is None


def test_stable_order(client: TestClient) -> None:
    pages = [client.get(f"{API}/products", params={"limit": 10, "offset": o}).json()["items"] for o in (0, 10, 20, 30)]
    ids = [p["id"] for page in pages for p in page]
    assert len(ids) == len(set(ids)) == 35
    # Same order on every request (sorted by name, then id, using the database's collation).
    again = [
        p["id"]
        for o in (0, 10, 20, 30)
        for p in client.get(f"{API}/products", params={"limit": 10, "offset": o}).json()["items"]
    ]
    assert again == ids


def test_oversized_page_is_capped(client: TestClient) -> None:
    body = client.get(f"{API}/products", params={"limit": 1000}).json()
    assert body["limit"] == 100
    assert len(body["items"]) <= 100


# --- detail --------------------------------------------------------------


def test_product_detail(client: TestClient) -> None:
    raw = read_sample()["products"][0]
    body = client.get(f"{API}/products/{raw['id']}").json()
    assert body["name"] == raw["name"]
    assert body["gtin"] == raw["gtin"]
    assert body["provenance"]["url"] == raw["provenance"]["url"]
    assert [e["text"] for e in body["ingredients"]] == [e["text"] for e in raw["ingredients"]]
    assert body["nutrition"]["sodiumMg"] == raw["nutrition"]["sodiumMg"]


def test_unknown_nutrient_stays_null(client: TestClient) -> None:
    raw = next(p for p in read_sample()["products"] if p["nutrition"].get("fibreG") is None)
    body = client.get(f"{API}/products/{raw['id']}").json()
    assert body["nutrition"]["fibreG"] is None


def test_unknown_product(client: TestClient) -> None:
    res = client.get(f"{API}/products/no-such-thing")
    assert res.status_code == 404
    assert res.headers["content-type"].startswith("application/problem+json")
    assert "no-such-thing" in res.json()["detail"]


# --- vocabulary ----------------------------------------------------------


def test_vocabulary(client: TestClient) -> None:
    res = client.get(f"{API}/vocabulary")
    body = res.json()
    flour = next(i for i in body["ingredients"] if i["id"] == "refined-wheat-flour")
    assert "maida" in flour["synonyms"]
    sugars = next(g for g in body["groups"] if g["id"] == "added-sugars")
    assert "jaggery" in sugars["members"]
    assert sugars["rationale"]
    palm_total = client.get(f"{API}/products", params={"in": "palm-oil"}).json()["total"]
    assert body["counts"]["palm-oil"] == palm_total


def test_vocabulary_etag(client: TestClient) -> None:
    etag = client.get(f"{API}/vocabulary").headers["etag"]
    res = client.get(f"{API}/vocabulary", headers={"If-None-Match": etag})
    assert res.status_code == 304


# --- errors and health ---------------------------------------------------


def test_invalid_parameter_is_named(client: TestClient) -> None:
    res = client.get(f"{API}/products", params={"limit": "abc"})
    assert res.status_code == 422
    body = res.json()
    assert res.headers["content-type"].startswith("application/problem+json")
    assert body["errors"][0]["parameter"] == "limit"
    assert "limit" in body["detail"]


def test_internal_error_is_generic(
    client: TestClient, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    from app.api import catalog

    def boom(*_: object) -> None:
        raise RuntimeError('relation "catalog.secret" does not exist at SELECT * FROM x')

    monkeypatch.setattr(catalog, "_known_terms", boom)
    with caplog.at_level(logging.ERROR, logger="app.api"):
        res = client.get(f"{API}/products", params={"in": "oats"})
    assert res.status_code == 500
    text = res.text
    assert "catalog.secret" not in text and "Traceback" not in text and "SELECT" not in text
    assert res.json()["code"] == "internal-error"
    assert "catalog.secret" in caplog.text  # details go to the server log


def test_health_ok(client: TestClient) -> None:
    res = client.get(f"{API}/health")
    assert res.status_code == 200
    assert res.json()["checks"]["database"] == "ok"


def test_health_database_down() -> None:
    dead = create_engine("postgresql+psycopg://nobody:x@127.0.0.1:1/none", connect_args={"connect_timeout": 1})
    with TestClient(create_app(dead), raise_server_exceptions=False) as c:
        res = c.get(f"{API}/health")
    assert res.status_code == 503
    assert res.json()["failing"] == ["database"]


# --- read-only -----------------------------------------------------------


@pytest.mark.parametrize(
    ("method", "path"),
    [
        ("POST", "/products"),
        ("PUT", "/products/x"),
        ("PATCH", "/products/x"),
        ("DELETE", "/products/x"),
        ("POST", "/vocabulary"),
        ("DELETE", "/vocabulary"),
    ],
)
def test_no_catalog_writes(client: TestClient, method: str, path: str) -> None:
    before = client.get(f"{API}/products").json()["total"]
    res = client.request(method, f"{API}{path}", json={"id": "x", "name": "Injected"})
    assert res.status_code in (404, 405)
    assert client.get(f"{API}/products").json()["total"] == before
