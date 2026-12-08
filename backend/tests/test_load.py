"""Catalog loading: validation first, one transaction, idempotent, never touches profiles."""

from __future__ import annotations

import copy
import uuid
from typing import Any

import pytest
from sqlalchemy import Engine, text

from app.ingest import load as load_module
from app.ingest.load import CatalogInvalid, load_catalog
from app.ingest.sample import read_sample


def _ids(engine: Engine) -> list[str]:
    with engine.connect() as conn:
        return list(conn.execute(text("SELECT id FROM catalog.product ORDER BY id")).scalars())


def _snapshot(engine: Engine) -> list[Any]:
    with engine.connect() as conn:
        return [
            tuple(r)
            for r in conn.execute(
                text("SELECT id, name, composition, ingredients::text FROM catalog.product ORDER BY id")
            )
        ]


def test_loading_twice_gives_each_product_once(clean_db: Engine) -> None:
    sample = read_sample()
    first = load_catalog(clean_db, sample, "sample")
    before = _snapshot(clean_db)
    second = load_catalog(clean_db, sample, "sample")
    assert first.products == second.products == 35
    assert len(_ids(clean_db)) == 35
    assert _snapshot(clean_db) == before


def test_invalid_catalog_loads_nothing(clean_db: Engine) -> None:
    sample = read_sample()
    load_catalog(clean_db, sample, "sample")
    before = _snapshot(clean_db)

    broken = copy.deepcopy(sample)
    broken["products"].append(copy.deepcopy(broken["products"][0]))  # duplicated id
    dup_id = broken["products"][0]["id"]
    with pytest.raises(CatalogInvalid) as exc:
        load_catalog(clean_db, broken, "sample")
    assert any(dup_id in e.message for e in exc.value.errors)
    assert _snapshot(clean_db) == before
    with clean_db.connect() as conn:
        assert conn.execute(text("SELECT count(*) FROM catalog.catalog_load")).scalar_one() == 1


def test_cli_exits_non_zero_on_invalid_data(clean_db: Engine, monkeypatch: pytest.MonkeyPatch) -> None:
    broken = read_sample()
    broken["products"].append(copy.deepcopy(broken["products"][0]))
    monkeypatch.setattr(load_module, "read_sample", lambda: broken)
    monkeypatch.setattr(load_module, "loader_engine", lambda: clean_db)
    assert load_module.main(["--source", "sample"]) == 1
    assert _ids(clean_db) == []


def test_removed_products_are_deleted(clean_db: Engine) -> None:
    sample = read_sample()
    load_catalog(clean_db, sample, "sample")
    smaller = copy.deepcopy(sample)
    gone = smaller["products"].pop()["id"]
    result = load_catalog(clean_db, smaller, "sample")
    assert result.removed == 1
    assert gone not in _ids(clean_db)


def test_failure_mid_load_keeps_previous_catalog(clean_db: Engine, monkeypatch: pytest.MonkeyPatch) -> None:
    sample = read_sample()
    load_catalog(clean_db, sample, "sample")
    before = _snapshot(clean_db)

    def boom(*_: object) -> None:
        raise RuntimeError("disk full")

    monkeypatch.setattr(load_module, "_replace_vocabulary", boom)
    with pytest.raises(RuntimeError):
        load_catalog(clean_db, sample, "sample")
    assert _snapshot(clean_db) == before


def test_reload_leaves_profiles_unchanged(clean_db: Engine) -> None:
    pid = uuid.uuid4()
    with clean_db.begin() as conn:
        conn.execute(text("INSERT INTO userdata.profile (id, token_hash) VALUES (:p, '\\x01')"), {"p": pid})
        conn.execute(text("INSERT INTO userdata.profile_preference VALUES (:p, 'vegan', '{low-sugar}')"), {"p": pid})
        conn.execute(text("INSERT INTO userdata.profile_term VALUES (:p, 'palm-oil', 'avoid', 0)"), {"p": pid})

    def profile_rows() -> list[Any]:
        with clean_db.connect() as conn:
            return [
                list(conn.execute(text("SELECT id, token_hash, created_at, updated_at FROM userdata.profile"))),
                list(conn.execute(text("SELECT * FROM userdata.profile_preference"))),
                list(conn.execute(text("SELECT * FROM userdata.profile_term"))),
            ]

    before = profile_rows()
    load_catalog(clean_db, read_sample(), "sample")
    load_catalog(clean_db, read_sample(), "sample")
    assert profile_rows() == before


def test_new_synonym_changes_composition_on_reload(clean_db: Engine) -> None:
    """A label that uses a new synonym gets the matching ingredient once the vocabulary has it."""
    sample = read_sample()
    product = copy.deepcopy(sample["products"][0])
    product.update(id="test-gur", gtin=None, ingredients=[{"text": "Oats"}, {"text": "Desi khand"}])
    sample["products"].append(product)

    # Before: "Desi khand" is not in the vocabulary, so the sample catalog (strict) refuses the product.
    with pytest.raises(CatalogInvalid):
        load_catalog(clean_db, sample, "sample")

    jaggery = next(i for i in sample["vocabulary"]["ingredients"] if i["id"] == "jaggery")
    jaggery.setdefault("synonyms", []).append("desi khand")
    load_catalog(clean_db, sample, "sample")
    with clean_db.connect() as conn:
        comp = conn.execute(text("SELECT composition FROM catalog.product WHERE id = 'test-gur'")).scalar_one()
    assert {"jaggery", "added-sugars"} <= set(comp)


def test_every_sample_product_is_complete(sample_db: Engine) -> None:
    """The sample goes through the same pipeline as the India catalog, and every product is fully recognised."""
    with sample_db.connect() as conn:
        statuses = conn.execute(text("SELECT label_status, count(*) FROM catalog.product GROUP BY 1")).all()
        unrecognised = conn.execute(
            text("SELECT count(*) FROM catalog.product WHERE unrecognised <> '[]'")
        ).scalar_one()
        eligible = conn.execute(text("SELECT count(*) FROM catalog.product_features WHERE eligible_base")).scalar_one()
        load = conn.execute(text("SELECT source, summary FROM catalog.catalog_load")).one()
    assert statuses == [("complete", 35)]
    assert unrecognised == 0
    assert eligible == 35
    assert load.source == "sample"
    assert load.summary["labelStatus"] == {"complete": 35, "partial": 0, "missing": 0}
    # The sample has no OFF category tags: shelves come from names alone.
    shelves = {k: v["products"] for k, v in load.summary["shelves"].items() if v["products"]}
    assert shelves == {
        "breakfast-cereals": 4,
        "muesli-granola": 4,
        "biscuits-cookies": 2,
        "namkeen": 7,
        "instant-noodles": 4,
        "chocolates": 2,
        "spreads": 3,
        "breads-rusks": 1,
        "sauces-ketchup": 3,
    }
    assert all(v["complete"] == v["products"] for v in load.summary["shelves"].values())
