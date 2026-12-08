"""Curated overrides: the sample's corrections, fixes that survive refreshes, and orphans."""

from __future__ import annotations

import json
from dataclasses import replace
from typing import Any

import pytest

from app.ingest import sample_overrides
from app.ingest.derive import label_status
from app.ingest.off_map import MappedProduct, OffEntry, map_record, record_from_row
from app.ingest.overrides import IngredientFix, Override, apply_override, apply_overrides, load_overrides
from app.ingest.resolve import ResolvedEntry, resolve_entries

from .test_vectors import REAL_VOCABULARY, load

CURATED = json.loads(sample_overrides.PRODUCTS.read_text())
OVERRIDES = load_overrides()


def tree(entries: list[OffEntry]) -> list[dict[str, Any]]:
    out = []
    for e in entries:
        item: dict[str, Any] = {"text": e.text}
        if e.explicit_id:
            item["id"] = e.explicit_id
        if e.contains:
            item["contains"] = tree(e.contains)
        out.append(item)
    return out


def test_sample_overrides_are_up_to_date() -> None:
    assert sample_overrides.main(["--check"]) == 0


@pytest.mark.parametrize("curated", CURATED, ids=lambda p: p["gtin"])
def test_overrides_reproduce_the_curated_sample(curated: dict[str, Any]) -> None:
    raw = sample_overrides.map_snapshot(sample_overrides.latest_snapshot(curated["gtin"]))
    product = apply_override(raw, OVERRIDES[curated["gtin"]])
    assert (product.name, product.brand, product.category) == (curated["name"], curated["brand"], curated["category"])
    assert product.net_quantity == (curated["netQuantity"]["value"], curated["netQuantity"]["unit"])
    assert product.entries is not None
    want = json.loads(json.dumps(curated["ingredients"]))
    assert tree(product.entries) == want
    # Every sample product stays fully recognised through the new pipeline.
    resolved = resolve_entries(product.entries, REAL_VOCABULARY, {})
    assert label_status(resolved) == "complete", [e.text for e in walk_unresolved(resolved)]


def walk_unresolved(entries: list[ResolvedEntry]) -> list[ResolvedEntry]:
    out = []
    for e in entries:
        if e.id is None:
            out.append(e)
        out.extend(walk_unresolved(e.contains))
    return out


ROW = load("off-map/rows.json")[0]["row"]


def export_row(version: int) -> MappedProduct:
    """The same product in two exports: the newer one reorders the label and adds an entry."""
    tree_v1 = [{"id": "en:wheat-flour", "text": "Wheat flour"}, {"id": "en:salt", "text": "lodised salt"}]
    tree_v2 = [{"id": "en:salt", "text": "LODISED SALT"}, {"id": "en:sugar", "text": "Sugar"}, *tree_v1[:1]]
    row = {**ROW, "ingredients": json.dumps(tree_v1 if version == 1 else tree_v2)}
    result = map_record(record_from_row(row), f"2026-1{version}-01")
    assert isinstance(result, MappedProduct)
    return result


def test_ingredient_fix_survives_a_refresh() -> None:
    fix = Override(ingredientFixes=[IngredientFix(match="lodised salt", text="Iodised salt", id="salt")])
    for version in (1, 2):
        product = apply_override(export_row(version), fix)
        assert product.entries is not None
        salt = next(e for e in product.entries if "salt" in e.text.lower())
        assert (salt.text, salt.explicit_id) == ("Iodised salt", "salt")
        resolved = resolve_entries(product.entries, REAL_VOCABULARY, {})
        assert next(r for r in resolved if r.text == "Iodised salt").via == "override"


def test_fix_applies_inside_sub_ingredients() -> None:
    product = replace(export_row(1), entries=[OffEntry("Masala", contains=[OffEntry("Sault")])])
    fixed = apply_override(product, Override(ingredientFixes=[IngredientFix(match="sault", text="Salt")]))
    assert fixed.entries is not None
    assert fixed.entries[0].contains[0].text == "Salt"


def test_orphan_override_is_reported_not_applied() -> None:
    products = {"8900000000011": export_row(1)}
    orphans = apply_overrides(
        products, {"8900000000011": Override(name="Renamed"), "8999999999999": Override(name="X")}
    )
    assert orphans == ["8999999999999"]
    assert products["8900000000011"].name == "Renamed"


def test_malformed_override_names_the_file(tmp_path) -> None:
    (tmp_path / "123.json").write_text('{"nmae": "typo"}')
    with pytest.raises(ValueError, match=r"123\.json"):
        load_overrides(tmp_path)
