"""Search on incomplete labels (ingredient-search, as modified by the India catalog)."""

from __future__ import annotations

from typing import Any

import pytest
from fastapi.testclient import TestClient

API = "/api/v1"
# The India fixture (tests/test_load_india.py, rows_v1):
COMPLETE = "off-8900000000001"  # biscuit: wheat flour, sugar, palmolein (complete)
KOKUM = "off-8900000000002"  # sugar, kokum, sorghum syrup solids (partial; may contain peanuts)
MISSING = "off-8900000000003"  # no ingredient list
CHIPS = "off-8900000000004"  # potato, sorghum syrup solids, spices (chilli, "fractionated palm oil blend") (partial)
COOKIES = "off-8900000000005"  # maida, butter, sorghum syrup solids (partial)
# Nutrition per 100 g: biscuit, kokum and namkeen protein 7 g, sodium 300 mg; chips protein 12 g, sodium not
# stated; cookies protein 3 g, sodium 50 mg. Shelves: biscuit and cookies on biscuits-cookies, namkeen on
# namkeen, chips on chips-crisps.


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
    assert chips["ingredients"][1] == {"text": "Sorghum syrup solids", "id": None, "contains": []}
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


def test_shelf_with_an_exclusion(india_client: TestClient) -> None:
    assert ids(search(india_client, shelf="biscuits-cookies")) == {COMPLETE, COOKIES}
    body = search(india_client, shelf="biscuits-cookies", ex="milk-and-dairy")
    assert ids(body) == {COMPLETE}
    assert body["ignoredShelf"] is None
    assert "leftOutNutrition" not in body or body["leftOutNutrition"] is None


def test_unknown_shelf_is_ignored_and_reported(india_client: TestClient) -> None:
    body = search(india_client, shelf="no-such-shelf")
    assert body["ignoredShelf"] == "no-such-shelf"
    assert ids(body) == {COMPLETE, KOKUM, MISSING, CHIPS, COOKIES}


def test_protein_minimum(india_client: TestClient) -> None:
    assert ids(search(india_client, protein_min=10)) == {CHIPS}
    assert ids(search(india_client, protein_min=5)) == {COMPLETE, KOKUM, MISSING, CHIPS}


def test_thresholds_combine(india_client: TestClient) -> None:
    assert ids(search(india_client, protein_min=5, sugar_max=10)) == {CHIPS}


def test_unstated_nutrient_does_not_pass_and_is_counted(india_client: TestClient) -> None:
    body = search(india_client, sodium_max=120)
    assert ids(body) == {COOKIES}
    assert body["leftOutNutrition"] == 1  # chips: sodium not stated; the 300 mg products fail on value
    body = search(india_client, sodium_max=120, shelf="chips-crisps")
    assert (ids(body), body["leftOutNutrition"]) == (set(), 1)
    body = search(india_client, sodium_max=120, protein_min=20)
    assert body["leftOutNutrition"] == 0  # chips states protein 12 g: it fails on value, not on missing data


@pytest.mark.parametrize("param", ["sodium_max", "protein_min"])
def test_invalid_threshold(india_client: TestClient, param: str) -> None:
    for value in ("-5", "lots"):
        res = india_client.get(f"{API}/products", params={param: value})
        assert res.status_code == 422, res.text
        assert param in res.text


def test_shelves_endpoint(india_client: TestClient) -> None:
    res = india_client.get(f"{API}/shelves")
    assert res.status_code == 200
    shelves = res.json()["shelves"]
    assert [x["id"] for x in shelves][:3] == ["breakfast-cereals", "muesli-granola", "oats"]
    by_id = {x["id"]: x for x in shelves}
    assert by_id["biscuits-cookies"] == {
        "id": "biscuits-cookies",
        "name": "Biscuits and cookies",
        "products": 2,
        "complete": 1,
    }
    assert by_id["namkeen"]["products"] == 1
    assert by_id["protein-bars"]["products"] == 0
    again = india_client.get(f"{API}/shelves", headers={"If-None-Match": res.headers["ETag"]})
    assert again.status_code == 304


NUTRIENT_CASES: list[dict[str, float]] = [
    {"protein_min": 10},
    {"protein_min": 5, "sugar_max": 10},
    {"sodium_max": 120},
    {"sodium_max": 120, "protein_min": 20},
    {"satfat_max": 10, "fibre_min": 0},
    {"added_sugar_max": 5},
]


@pytest.mark.parametrize("bounds", NUTRIENT_CASES, ids=str)
def test_sql_nutrient_filter_matches_the_shared_rule(india_client: TestClient, india_db, bounds) -> None:  # type: ignore[no-untyped-def]
    """The API's SQL and app.domain.match (the rule shared/test-vectors/nutrient-filters.json fixes) agree."""
    from sqlalchemy import text

    from app.domain.match import left_out_for_nutrition, passes_nutrients

    with india_db.connect() as conn:
        rows = conn.execute(
            text(
                "SELECT id, protein_g, fibre_g, total_sugars_g, added_sugars_g, sodium_mg, sat_fat_g"
                " FROM catalog.product"
            )
        ).all()
    nutrition = {
        r.id: {
            "proteinG": r.protein_g,
            "fibreG": r.fibre_g,
            "totalSugarsG": r.total_sugars_g,
            "addedSugarsG": r.added_sugars_g,
            "sodiumMg": r.sodium_mg,
            "satFatG": r.sat_fat_g,
        }
        for r in rows
    }
    body = search(india_client, limit=100, **bounds)
    assert ids(body) == {i for i, n in nutrition.items() if passes_nutrients(n, bounds)}
    assert body["leftOutNutrition"] == sum(1 for n in nutrition.values() if left_out_for_nutrition(n, bounds))


def test_product_carries_shelves_and_pack_marks(india_client: TestClient) -> None:
    body = india_client.get(f"{API}/products/{COMPLETE}").json()
    assert (body["shelves"], body["dietMarks"]) == (["biscuits-cookies"], ["vegetarian"])
    body = india_client.get(f"{API}/products/{KOKUM}").json()
    assert (body["shelves"], body["dietMarks"]) == ([], [])
