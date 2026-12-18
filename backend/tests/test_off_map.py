"""OFF record mapping (catalog-ingestion, "Field mapping"), from shared/test-vectors/off-map/."""

from __future__ import annotations

from typing import Any

import pytest

from app.ingest.categories import load_category_map
from app.ingest.off_map import (
    MappedProduct,
    OffEntry,
    Skipped,
    map_record,
    nutrition_complete,
    record_from_api,
    record_from_row,
)

from .test_vectors import load

API_RECORDS = load("off-map/api-records.json")
ROWS = load("off-map/rows.json")
RULES = load_category_map()


def entry_json(e: OffEntry) -> dict[str, Any]:
    out: dict[str, Any] = {"text": e.text}
    if e.off_id:
        out["offId"] = e.off_id
    if e.contains:
        out["contains"] = [entry_json(c) for c in e.contains]
    return out


def as_json(p: MappedProduct) -> dict[str, Any]:
    return {
        "id": p.id,
        "gtin": p.gtin,
        "name": p.name,
        "brand": p.brand,
        "category": p.category,
        "netQuantity": None if p.net_quantity is None else {"value": p.net_quantity[0], "unit": p.net_quantity[1]},
        "nutrition": p.nutrition,
        "nutritionComplete": nutrition_complete(p.nutrition),
        "entries": None if p.entries is None else [entry_json(e) for e in p.entries],
        "ingredientsText": p.ingredients_text,
        "allergens": p.allergens,
        "traces": p.traces,
        "dietMarks": p.diet_marks,
        "novaGroup": p.nova_group,
        "popularity": p.popularity,
        "url": p.url,
        "droppedFragments": p.dropped_fragments,
    }


def assert_subset(got: Any, want: Any, path: str = "") -> None:
    """Every key in `want` must match; extra keys in `got` are fine."""
    if isinstance(want, dict):
        assert isinstance(got, dict), path
        for key, value in want.items():
            assert key in got, f"{path}.{key} missing"
            assert_subset(got[key], value, f"{path}.{key}")
    else:
        assert got == want, f"{path}: {got!r} != {want!r}"


@pytest.mark.parametrize("case", API_RECORDS, ids=lambda c: c["name"])
def test_api_record_matches_typescript(case: dict[str, Any]) -> None:
    result = map_record(record_from_api(case["product"]), "2026-12-01")
    assert isinstance(result, MappedProduct)
    got = as_json(result)
    # The TypeScript importer omits optional nutrients it does not know; we keep them as None.
    nutrition = {k: v for k, v in got["nutrition"].items() if v is not None}
    assert_subset({**got, "nutrition": nutrition}, case["expected"])
    assert nutrition.keys() == case["expected"]["nutrition"].keys()


@pytest.mark.parametrize("case", ROWS, ids=lambda c: c["name"])
def test_export_row(case: dict[str, Any]) -> None:
    result = map_record(record_from_row(case["row"]), "2026-12-01", RULES)
    if "skipped" in case["expected"]:
        assert isinstance(result, Skipped)
        assert result.reason == case["expected"]["skipped"]
        return
    assert isinstance(result, MappedProduct)
    assert_subset(as_json(result), case["expected"])


def _entries_of(tree: list[dict[str, Any]]) -> list[dict[str, Any]]:
    product = {"code": "123", "product_name": "Muesli", "ingredients": tree}
    result = map_record(record_from_api(product), "2026-12-01")
    assert isinstance(result, MappedProduct) and result.entries is not None
    return [entry_json(e) for e in result.entries]


def test_unsplit_list_is_split_at_top_level_commas() -> None:
    tree = [
        {"text": "Rolled Oats, Millet Flakes (Jowar, Ragi), Quinoa Flakes", "id": "en:rolled-oats-millet-flakes"},
        {"text": "Sugar", "id": "en:sugar"},
    ]
    assert _entries_of(tree) == [
        {"text": "Rolled Oats"},
        {"text": "Millet Flakes (Jowar, Ragi)"},
        {"text": "Quinoa Flakes"},
        {"text": "Sugar", "offId": "en:sugar"},
    ]


def test_additive_code_list_is_split_and_decimal_scraps_dropped() -> None:
    assert _entries_of([{"text": "412,466"}, {"text": "0,1"}]) == [{"text": "412"}, {"text": "466"}]


def test_what_off_parsed_or_an_advisory_is_not_split() -> None:
    parsed = {"text": "Seeds, mixed", "ingredients": [{"text": "Flax"}]}
    advisory = {"text": "Rolled Oat Flakes allergen advice: may contain wheat, barley"}
    got = _entries_of([parsed, advisory])
    assert [e["text"] for e in got] == ["Seeds, mixed", "Rolled Oat Flakes allergen advice: may contain wheat, barley"]


def test_allergen_names_after_a_may_contain_advisory_are_dropped() -> None:
    # Dairy Milk 7622201822163: OFF nests "May Contain Tree Nuts" and leaves the rest of the list as siblings.
    tree = [
        {"text": "Sugar", "id": "en:sugar"},
        {"text": "Allergen Information", "ingredients": [{"text": "May Contain Tree Nuts"}]},
        {"text": "Wheat", "id": "en:wheat"},
        {"text": "Barley and Soy"},
    ]
    assert [e["text"] for e in _entries_of(tree)] == ["Sugar"]


def test_allergen_names_after_a_facility_advisory_are_dropped() -> None:
    tree = [
        {"text": "Noodle", "id": "en:noodle"},
        {"text": "Manufactured in a facility that also processes celeries"},
        {"text": "EGGS", "id": "en:egg"},
        {"text": "FISH", "id": "en:fish"},
        {"text": "BARLEY et NUTS"},
        {"text": "pistachio"},
        {"text": "and wheat"},
    ]
    assert [e["text"] for e in _entries_of(tree)] == [
        "Noodle",
        "Manufactured in a facility that also processes celeries",
    ]


def test_dropping_stops_at_the_first_sibling_that_is_not_an_allergen() -> None:
    # Tender Coconut 8906082371545: "Contains Oligofructose" is a real ingredient.
    tree = [
        {"text": "May contain cashewnuts"},
        {"text": "Milk"},
        {"text": "Contains Oligofructose", "id": "en:oligofructose"},
        {"text": "Wheat"},
    ]
    assert [e["text"] for e in _entries_of(tree)] == ["May contain cashewnuts", "Contains Oligofructose", "Wheat"]


def test_allergen_names_without_an_advisory_are_ingredients() -> None:
    tree = [{"text": "Milk"}, {"text": "Contains", "ingredients": [{"text": "Wheat"}]}, {"text": "Soy"}]
    assert [e["text"] for e in _entries_of(tree)] == ["Milk", "Wheat", "Soy"]


def test_flavour_qualifiers_next_to_a_flavouring_are_dropped() -> None:
    # "Natural and Nature Identical Flavouring Substances", as OFF splits it.
    tree = [
        {"text": "Sugar"},
        {"text": "Natural"},
        {"text": "Nature Identical Flavouring"},
        {"text": "Substances"},
        {"text": "Natural (Rock salt)", "ingredients": [{"text": "Rock salt"}]},
    ]
    assert [e["text"] for e in _entries_of(tree)] == ["Sugar", "Nature Identical Flavouring", "Natural (Rock salt)"]
    # Not next to a flavour or colour word: kept.
    assert [e["text"] for e in _entries_of([{"text": "Natural"}, {"text": "Sugar"}])] == ["Natural", "Sugar"]


def test_leading_connectors_and_bare_and_are_dropped() -> None:
    tree = [
        {"text": "Thickeners", "ingredients": [{"text": "508"}, {"text": "and 412"}, {"text": "& 415"}]},
        {"text": "and", "ingredients": [{"text": "Salt"}]},
        {"text": "Eii"},
    ]
    got = _entries_of(tree)
    assert [c["text"] for c in got[0]["contains"]] == ["508", "412", "415"]
    assert [e["text"] for e in got[1:]] == ["Salt"]


def test_low_comma_code_lists_are_split() -> None:
    tree = [{"text": "442\u201a476"}, {"text": "INS 322\u201a e471"}, {"text": "1\u201a2-Hexanediol"}]
    assert [e["text"] for e in _entries_of(tree)] == ["442", "476", "INS 322", "e471", "1\u201a2-Hexanediol"]


def test_headers_and_packaging_notes() -> None:
    tree = [
        {"text": "Spice Content", "ingredients": [{"text": "Coriander"}]},
        {"text": "Proprietary Food", "ingredients": [{"text": "Sugar"}]},
        {"text": "Marketed by", "ingredients": [{"text": "Some Foods Ltd"}]},
        {"text": "Numbers referred above are as per the Intermational Numbering System"},
        {"text": "10DISED SALT"},
        {"text": "Acidity Regulator (330) Numbers in brackets as per International Numbering System"},
    ]
    # A note joined to a real ingredient keeps the ingredient.
    assert [e["text"] for e in _entries_of(tree)] == [
        "Coriander",
        "Sugar",
        "Iodised SALT",
        "Acidity Regulator (330) Numbers in brackets as per International Numbering System",
    ]


def test_an_advisory_inside_an_ingredients_own_list_does_not_drop_what_follows() -> None:
    chips = {"text": "Choco Chips", "ingredients": [{"text": "Sugar"}, {"text": "May contain traces of nuts"}]}
    tree = [chips, {"text": "Milk Solids"}, {"text": "Wheat"}]
    assert [e["text"] for e in _entries_of(tree)] == ["Choco Chips", "Milk Solids", "Wheat"]


def test_a_product_with_no_name_falls_back_to_its_generic_name() -> None:
    row = {
        "code": "00034872",
        "lang": "en",
        "product_name": [],
        "generic_name": [{"lang": "en", "text": "Roasted chana"}],
    }
    result = map_record(record_from_row(row), "2026-12-01")
    assert isinstance(result, MappedProduct) and result.name == "Roasted chana"
    # A product name, when there is one, wins.
    named = {**row, "product_name": [{"lang": "main", "text": "Chana Jor"}]}
    assert (r := map_record(record_from_row(named), "2026-12-01")) and isinstance(r, MappedProduct)
    assert r.name == "Chana Jor"
    # Neither: still skipped.
    assert isinstance(map_record(record_from_row({**row, "generic_name": None}), "2026-12-01"), Skipped)
