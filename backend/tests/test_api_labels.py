"""Search on incomplete labels (ingredient-search, as modified by the India catalog)."""

from __future__ import annotations

from typing import Any

from fastapi.testclient import TestClient

API = "/api/v1"
# The India fixture (tests/test_load_india.py, rows_v1):
COMPLETE = "off-8900000000001"  # biscuit: wheat flour, sugar, palmolein (complete)
KOKUM = "off-8900000000002"  # sugar, kokum, INS 471 (partial; may contain peanuts)
MISSING = "off-8900000000003"  # no ingredient list
CHIPS = "off-8900000000004"  # potato, INS 471, spices (chilli, "fractionated palm oil blend") (partial)
COOKIES = "off-8900000000005"  # maida, butter, INS 471 (partial)


def search(client: TestClient, **params: Any) -> dict[str, Any]:
    res = client.get(f"{API}/products", params=params)
    assert res.status_code == 200, res.text
    return res.json()


def ids(body: dict[str, Any]) -> set[str]:
    return {p["id"] for p in body["items"]}


def test_no_filters_lists_every_label_status(india_client: TestClient) -> None:
    body = search(india_client)
    assert ids(body) == {COMPLETE, KOKUM, MISSING, CHIPS, COOKIES}
    statuses = {p["id"]: p["labelStatus"] for p in body["items"]}
    assert statuses[MISSING] == "missing" and statuses[KOKUM] == "partial" and statuses[COMPLETE] == "complete"


def test_missing_label_never_matches_a_filter(india_client: TestClient) -> None:
    assert MISSING not in ids(search(india_client, ex="palm-oil"))
    assert MISSING not in ids(search(india_client, ex="peanuts"))


def test_partial_label_passes_an_exclude_and_is_marked(india_client: TestClient) -> None:
    body = search(india_client, ex="palm-oil")
    assert KOKUM in ids(body) and COOKIES in ids(body)
    assert next(p for p in body["items"] if p["id"] == KOKUM)["labelStatus"] == "partial"


def test_excluded_name_inside_unrecognised_text(india_client: TestClient) -> None:
    # Chips: palm oil is not recognised anywhere, but "fractionated palm oil blend" is in an unrecognised entry.
    assert CHIPS not in ids(search(india_client, ex="palm-oil"))
    assert CHIPS not in ids(search(india_client, ex="palm-oil-group"))
    assert CHIPS in ids(search(india_client, ex="milk-and-dairy"))


def test_recognised_exclude_still_removes(india_client: TestClient) -> None:
    assert COMPLETE not in ids(search(india_client, ex="palm-oil"))  # palmolein, through the taxonomy


def test_include_uses_recognised_ingredients_only(india_client: TestClient) -> None:
    assert ids(search(india_client, **{"in": "palm-oil"})) == {COMPLETE}  # the text hit is not evidence
    assert ids(search(india_client, **{"in": "sugar"})) == {COMPLETE, KOKUM}


def test_complete_only(india_client: TestClient) -> None:
    assert ids(search(india_client, complete=1)) == {COMPLETE}
    assert ids(search(india_client, ex="milk-and-dairy", complete="true")) == {COMPLETE}
    assert search(india_client, ex="milk-and-dairy", complete=0)["total"] == 3  # complete, kokum, chips


def test_traces_are_not_ingredients(india_client: TestClient) -> None:
    body = search(india_client, ex="peanuts")
    assert KOKUM in ids(body)  # "may contain peanuts" is not an ingredient
    kokum = next(p for p in body["items"] if p["id"] == KOKUM)
    assert "peanuts" in kokum["traces"] and "peanuts" not in kokum["composition"]


def test_detail_shows_unrecognised_entries_and_defaults(india_client: TestClient) -> None:
    chips = india_client.get(f"{API}/products/{CHIPS}").json()
    assert chips["ingredients"][1] == {"text": "INS 471", "id": None, "contains": []}
    assert chips["ingredients"][0]["id"] == "potato"
    assert chips["diets"]["jain"] == "no"
    missing = india_client.get(f"{API}/products/{MISSING}").json()
    assert (missing["brand"], missing["netQuantity"], missing["ingredients"]) == ("Unknown brand", None, [])
    assert missing["diets"] == {"vegetarian": "unknown", "eggetarian": "unknown", "vegan": "unknown", "jain": "unknown"}
    assert missing["novaGroup"] == 4


FILTERS = [
    ([], [], False),
    ([], ["palm-oil"], False),
    ([], ["palm-oil-group", "peanuts"], False),
    (["sugar"], [], False),
    (["added-sugars"], ["palm-oil"], False),
    ([], ["milk-and-dairy"], True),
    ([], [], True),
    (["potato"], ["chilli"], False),
]


def test_sql_filter_matches_the_shared_rule(india_client: TestClient, india_db) -> None:  # type: ignore[no-untyped-def]
    """The API's SQL and app.domain.match.passes_filters (the rule the shared vectors fix) agree."""
    from sqlalchemy import text

    from app.domain.match import passes_filters

    with india_db.connect() as conn:
        rows = conn.execute(text("SELECT id, composition, text_hits, label_status FROM catalog.product")).all()
    for inc, exc, complete in FILTERS:
        params: dict[str, Any] = {"limit": 100}
        if inc:
            params["in"] = ",".join(inc)
        if exc:
            params["ex"] = ",".join(exc)
        if complete:
            params["complete"] = 1
        want = {r.id for r in rows if passes_filters(r.composition, r.text_hits, r.label_status, inc, exc, complete)}
        assert ids(search(india_client, **params)) == want, (inc, exc, complete)
