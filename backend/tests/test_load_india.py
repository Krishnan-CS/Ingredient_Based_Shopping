"""Loading India snapshots (catalog-ingestion: idempotent refresh, run summary, coverage report)."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pytest
from sqlalchemy import Engine, text

from app.ingest import load as load_module
from app.ingest.load import load_build
from app.ingest.pipeline import Build, build_snapshot, load_vocabulary, summarise

from .off_fixture import product_row, write_snapshot

VOCABULARY, VOCAB_JSON = load_vocabulary()
TAXONOMY = {"en:palm-olein": ["en:palm-oil"], "en:refined-palmolein-oil": ["en:palm-olein"]}


def e(text_: str, off_id: str | None = None, *parts: dict[str, Any]) -> dict[str, Any]:
    node: dict[str, Any] = {"text": text_}
    if off_id:
        node["id"] = off_id
    if parts:
        node["ingredients"] = list(parts)
    return node


def nutriments(**values: float) -> list[dict[str, object]]:
    """An OFF nutriments list (per 100 g; sodium in g, as OFF gives it)."""
    return [
        {"name": n.replace("_", "-"), "value": v, "100g": v, "serving": None, "unit": "g"} for n, v in values.items()
    ]


def rows_v1() -> list[dict[str, object]]:
    return [
        product_row(
            "8900000000001",
            "Complete Biscuit",
            [e("Refined wheat flour", "en:wheat-flour"), e("Sugar"), e("Palmolein", "en:refined-palmolein-oil")],
            categories_tags=["en:snacks", "en:biscuits"],
            labels_tags=["en:green-dot-india", "en:vegetarian"],
        ),
        product_row(
            "8900000000002",
            "Kokum Candy",
            [e("Sugar"), e("Kokum"), e("Sorghum syrup solids", "en:sorghum-syrup-solids")],
            traces_tags=["en:peanuts"],
        ),
        product_row("8900000000003", "Mystery Namkeen", None, brands=None, quantity=None, product_quantity=None),
        product_row(
            "8900000000004",
            "Masala Chips",
            [
                e("Potato"),
                e("Sorghum syrup solids", "en:sorghum-syrup-solids"),
                e("Spices", "en:spice", e("Chilli"), e("Fractionated palm oil blend")),
            ],
            nutriments=nutriments(energy_kcal=520, proteins=12, carbohydrates=50, sugars=2, fat=30, saturated_fat=12),
        ),
        product_row(
            "8900000000005",
            "Butter Cookies",
            [e("Maida"), e("Butter"), e("Sorghum syrup solids", "en:sorghum-syrup-solids")],
            ingredients_analysis_tags=["en:non-vegetarian"],
            nutriments=nutriments(
                energy_kcal=480, proteins=3, carbohydrates=65, sugars=25, fat=22, saturated_fat=12, sodium=0.05
            ),
        ),
        product_row("8900000000006", None, [e("Sugar")]),  # no name: skipped
        product_row("8900000000001", "Duplicate Biscuit", [e("Sugar")]),  # duplicate barcode: skipped
    ]


def build_from(tmp_path: Path, date: str, rows: list[dict[str, object]], **kw: Any) -> Build:
    directory = write_snapshot(tmp_path / date, rows, {k: {"parents": v} for k, v in TAXONOMY.items()}, **kw)
    return build_snapshot(directory, VOCABULARY, VOCAB_JSON, overrides_dir=tmp_path / "no-overrides")


def catalog_rows(engine: Engine) -> list[tuple[Any, ...]]:
    with engine.connect() as conn:
        products = conn.execute(
            text(
                "SELECT id, name, brand, category, label_status, composition, text_hits, traces, diet_vegetarian, "
                "diet_vegan, ingredients, unrecognised, nutrition_complete, sodium_mg FROM catalog.product ORDER BY id"
            )
        ).all()
        features = conn.execute(text("SELECT * FROM catalog.product_features ORDER BY product_id")).all()
        counts = conn.execute(text("SELECT * FROM catalog.term_count ORDER BY term_id")).all()
    return [*products, *features, *counts]


def test_loads_every_named_product_with_a_label_status(clean_db: Engine, tmp_path: Path) -> None:
    result = load_build(clean_db, build_from(tmp_path, "2026-12-01", rows_v1(), obsolete=2))
    assert result.products == 5
    with clean_db.connect() as conn:
        status = dict(conn.execute(text("SELECT id, label_status FROM catalog.product")).all())
        biscuit = conn.execute(
            text("SELECT category, composition, brand FROM catalog.product WHERE id = 'off-8900000000001'")
        ).one()
        namkeen = conn.execute(
            text(
                "SELECT brand, category, net_qty_value, ingredients FROM catalog.product WHERE id = 'off-8900000000003'"
            )
        ).one()
        load = conn.execute(text("SELECT source, snapshot, status, summary FROM catalog.catalog_load")).one()
    assert status == {
        "off-8900000000001": "complete",
        "off-8900000000002": "partial",
        "off-8900000000003": "missing",
        "off-8900000000004": "partial",
        "off-8900000000005": "partial",
    }
    assert biscuit.category == "Biscuits"
    assert {"palm-oil", "refined-wheat-flour", "sugar", "added-sugars"} <= set(biscuit.composition)
    assert tuple(namkeen) == (None, "Snacks", None, [])
    assert (load.source, load.snapshot, load.status) == ("off-india", "2026-12-01", "succeeded")
    assert load.summary["skipped"] == {"duplicate-id": 1, "no-name": 1, "obsolete": 2}
    shelves = {k: v for k, v in load.summary["shelves"].items() if v["products"]}
    assert shelves == {
        "biscuits-cookies": {"products": 2, "complete": 1},
        "namkeen": {"products": 1, "complete": 0},
        "chips-crisps": {"products": 1, "complete": 0},
    }
    assert load.summary["dietMarks"] == {"vegetarian": 1}
    with clean_db.connect() as conn:
        rows = dict(conn.execute(text("SELECT id, shelves FROM catalog.product")).all())
        marks = conn.execute(text("SELECT diet_marks FROM catalog.product WHERE id = 'off-8900000000001'")).scalar()
    assert rows["off-8900000000001"] == ["biscuits-cookies"]
    assert rows["off-8900000000002"] == []
    assert marks == ["vegetarian"]


def test_same_snapshot_twice_gives_identical_rows(clean_db: Engine, tmp_path: Path) -> None:
    build = build_from(tmp_path, "2026-12-01", rows_v1())
    load_build(clean_db, build)
    first = catalog_rows(clean_db)
    second_result = load_build(clean_db, build_from(tmp_path, "2026-12-01", rows_v1()))
    assert catalog_rows(clean_db) == first
    assert second_result.removed == 0


def test_product_absent_from_a_newer_snapshot_is_removed(clean_db: Engine, tmp_path: Path) -> None:
    load_build(clean_db, build_from(tmp_path, "2026-12-01", rows_v1()))
    newer = [r for r in rows_v1() if r["code"] != "8900000000004"]
    newer.append(product_row("8900000000009", "New Product", [e("Sugar")]))
    result = load_build(clean_db, build_from(tmp_path, "2026-12-15", newer))
    with clean_db.connect() as conn:
        ids = {r[0] for r in conn.execute(text("SELECT id FROM catalog.product"))}
        features = {r[0] for r in conn.execute(text("SELECT product_id FROM catalog.product_features"))}
    assert result.removed == 1
    assert "off-8900000000004" not in ids and "off-8900000000009" in ids
    assert features == ids


@pytest.mark.parametrize("stage", ["staged", "vocabulary", "products", "counts"])
def test_failure_mid_load_keeps_the_old_catalog(
    clean_db: Engine, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, stage: str
) -> None:
    load_build(clean_db, build_from(tmp_path, "2026-12-01", rows_v1()))
    before = catalog_rows(clean_db)

    def fail(at: str) -> None:
        if at == stage:
            raise RuntimeError(f"injected failure at {at}")

    monkeypatch.setattr(load_module, "_checkpoint", fail)
    newer = [product_row("8900000000009", "New Product", [e("Sugar")])]
    with pytest.raises(RuntimeError, match="injected"):
        load_build(clean_db, build_from(tmp_path, "2026-12-15", newer))
    assert catalog_rows(clean_db) == before


def test_profiles_are_unchanged_by_a_load(clean_db: Engine, tmp_path: Path) -> None:
    with clean_db.begin() as conn:
        conn.execute(
            text(
                "INSERT INTO userdata.profile (id, token_hash) VALUES ('00000000-0000-0000-0000-000000000001', '\\x01')"
            )
        )
        conn.execute(
            text(
                "INSERT INTO userdata.profile_preference (profile_id, diet) VALUES "
                "('00000000-0000-0000-0000-000000000001', 'vegan')"
            )
        )
        before = conn.execute(text("SELECT * FROM userdata.profile_preference")).all()
    load_build(clean_db, build_from(tmp_path, "2026-12-01", rows_v1()))
    with clean_db.connect() as conn:
        assert conn.execute(text("SELECT * FROM userdata.profile_preference")).all() == before


def test_derived_columns(clean_db: Engine, tmp_path: Path) -> None:
    load_build(clean_db, build_from(tmp_path, "2026-12-01", rows_v1()))
    with clean_db.connect() as conn:
        rows = {r.id: r for r in conn.execute(text("SELECT * FROM catalog.product"))}
        feats = {r.product_id: r for r in conn.execute(text("SELECT * FROM catalog.product_features"))}
    candy, chips, cookies = rows["off-8900000000002"], rows["off-8900000000004"], rows["off-8900000000005"]
    assert "peanuts" in candy.traces and "peanuts" not in candy.composition
    assert {"palm-oil", "palm-oil-group"} <= set(chips.text_hits)
    assert chips.unrecognised == [
        {"position": [1], "text": "Sorghum syrup solids", "offId": "en:sorghum-syrup-solids"},
        {"position": [2, 1], "text": "Fractionated palm oil blend", "offId": None},
    ]
    assert chips.ingredients[2]["contains"][1] == {"text": "Fractionated palm oil blend", "id": None, "contains": []}
    assert chips.diet_jain == "no"  # potato is a root vegetable, whatever the label status
    assert cookies.diet_vegan == "no" and cookies.diet_vegetarian == "unknown"
    assert rows["off-8900000000001"].diet_vegetarian == "yes"
    assert rows["off-8900000000001"].sodium_mg == 300
    assert feats["off-8900000000001"].eligible_base is True
    assert feats["off-8900000000002"].eligible_base is False
    assert feats["off-8900000000001"].goal_low_sugar == 0  # 20 g: neither good nor poor


def test_coverage_ranks_the_most_common_gaps_first(tmp_path: Path) -> None:
    rows = rows_v1()
    summary = summarise(build_from(tmp_path, "2026-12-01", rows))
    texts = [row["text"] for row in summary["unrecognisedTexts"]]
    assert texts.index("Sorghum syrup solids") < texts.index("Kokum")
    assert summary["unrecognisedTexts"][0] == {"text": "Sorghum syrup solids", "products": 3}
    assert {"text": "Kokum", "products": 1} in summary["unrecognisedTexts"]
    assert summary["unmappedOffIds"][0] == {"offId": "en:sorghum-syrup-solids", "products": 3}
    assert summary["labelStatus"] == {"complete": 1, "partial": 3, "missing": 1}
    assert summary["dietDisagreements"]["products"] == 0  # cookies already "unknown": partial label
    total = summary["ingredientEntries"]
    assert summary["recognisedShare"] == round(summary["recognisedEntries"] / total, 4)


def test_orphan_overrides_and_off_disagreements_are_reported(tmp_path: Path) -> None:
    overrides = tmp_path / "overrides"
    overrides.mkdir()
    (overrides / "8999999999999.json").write_text('{"name": "Gone"}')
    rows = [
        product_row(
            "8900000000007", "Plain Rice Crackers", [e("Rice"), e("Salt")], ingredients_analysis_tags=["en:non-vegan"]
        )
    ]
    directory = write_snapshot(tmp_path / "2026-12-01", rows)
    summary = summarise(build_snapshot(directory, VOCABULARY, VOCAB_JSON, overrides_dir=overrides))
    assert summary["orphanOverrides"] == ["8999999999999"]
    assert summary["dietDisagreements"] == {"products": 1, "gtins": ["8900000000007"]}


def test_non_food_products_are_loaded_but_not_searched_or_counted(clean_db: Engine, tmp_path: Path) -> None:
    from app.api.catalog import Filters, search

    rows = [
        *rows_v1(),
        product_row("8900000000010", "Herbal Shampoo", [e("Aqua"), e("Sodium Laureth Sulfate")]),
        product_row("8900000000011", "Hair Oil", [e("Coconut Oil")], categories_tags=["en:hair-oil"]),
    ]
    build = build_from(tmp_path, "2026-12-01", rows)
    summary = summarise(build)
    load_build(clean_db, build)
    with clean_db.connect() as conn:
        categories = dict(conn.execute(text("SELECT id, category FROM catalog.product")).all())
        found = {p.id for p in search(conn, Filters(), 100, 0, None).items}
    assert categories["off-8900000000010"] == categories["off-8900000000011"] == "Non-food"
    assert "off-8900000000010" not in found and "off-8900000000011" not in found
    assert "off-8900000000001" in found
    assert summary["nonFood"] == 2
    assert summary["labelStatus"] == {"complete": 1, "partial": 3, "missing": 1}  # as without them


def test_shelf_and_term_counts_leave_non_food_out(clean_db: Engine, api_db: Engine, tmp_path: Path) -> None:
    from fastapi.testclient import TestClient

    from app.main import create_app

    soap = product_row(
        "8900000000012",
        "Butter Cookie Soap",
        [e("Coconut Oil"), e("Parfum")],
        categories_tags=["en:biscuits", "en:soaps"],
    )
    load_build(clean_db, build_from(tmp_path, "2026-12-01", [*rows_v1(), soap]))
    with clean_db.connect() as conn:
        soap_row = conn.execute(
            text("SELECT category, shelves FROM catalog.product WHERE id = 'off-8900000000012'")
        ).one()
        coconut = conn.execute(text("SELECT products FROM catalog.term_count WHERE term_id = 'coconut-oil'")).all()
    assert soap_row.category == "Non-food" and "biscuits-cookies" in soap_row.shelves
    assert coconut == []  # only the soap has coconut oil
    with TestClient(create_app(api_db), raise_server_exceptions=False) as client:
        shelves = {s["id"]: s for s in client.get("/api/v1/shelves").json()["shelves"]}
    assert shelves["biscuits-cookies"]["products"] == 2  # as without the soap
