"""Load a catalog into the serving database.

    python -m app.ingest.load --source sample

The data is validated first; if anything is invalid, nothing is loaded and the command exits non-zero.
Otherwise one transaction replaces the vocabulary, upserts products by id, deletes products that are
no longer present, recomputes composition and term counts, and records the run in catalog.catalog_load.
A failed load leaves the previous catalog in place. Preference profiles (schema userdata) are never touched.
"""

from __future__ import annotations

import argparse
import logging
import sys
from collections import Counter
from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any

from sqlalchemy import Connection, Engine, delete, func, insert, select, update
from sqlalchemy.dialects.postgresql import insert as pg_insert

from app.db import tables as t
from app.db.engine import loader_engine
from app.domain.catalog import Product, validate_catalog
from app.domain.match import composition_of
from app.domain.normalize import normalize
from app.domain.types import CatalogError, Vocabulary
from app.ingest.sample import read_sample

log = logging.getLogger("app.ingest.load")


class CatalogInvalid(Exception):
    def __init__(self, errors: list[CatalogError]):
        self.errors = errors
        super().__init__(f"{len(errors)} catalog error(s): " + "; ".join(e.message for e in errors[:5]))


@dataclass
class LoadResult:
    load_id: int
    products: int
    removed: int


SOURCES = {"sample": read_sample}


def load_catalog(engine: Engine, raw: Mapping[str, Any], source: str) -> LoadResult:
    validated = validate_catalog(raw)
    if validated.errors:
        raise CatalogInvalid(validated.errors)
    with engine.begin() as conn:
        return _load(conn, validated.products, validated.vocabulary, raw["vocabulary"], source)


def _load(
    conn: Connection, products: list[Product], vocabulary: Vocabulary, vocab_json: Mapping[str, Any], source: str
) -> LoadResult:
    load_id = conn.execute(
        insert(t.catalog_load).values(source=source, status="running").returning(t.catalog_load.c.id)
    ).scalar_one()

    _replace_vocabulary(conn, vocabulary, vocab_json)

    counts: Counter[str] = Counter()
    rows = []
    for p in products:
        comp = composition_of(p.ingredients, vocabulary)
        counts.update(comp)
        rows.append(_product_row(p, sorted(comp), load_id))

    ids = [r["id"] for r in rows]
    removed = conn.execute(delete(t.product).where(t.product.c.id.not_in(ids))).rowcount
    if rows:
        stmt = pg_insert(t.product).values(rows)
        stmt = stmt.on_conflict_do_update(
            index_elements=[t.product.c.id],
            set_={c.name: stmt.excluded[c.name] for c in t.product.columns if c.name != "id"},
        )
        conn.execute(stmt)

    conn.execute(delete(t.offer))
    offers = [
        {
            "product_id": p.id,
            "position": i,
            "source": o.source,
            "price_inr": o.price_inr,
            "mrp_inr": o.mrp_inr,
            "url": o.url,
            "available": o.available,
            "updated_at": o.updated_at,
        }
        for p in products
        for i, o in enumerate(p.data.offers)
    ]
    if offers:
        conn.execute(insert(t.offer), offers)

    conn.execute(delete(t.term_count))
    if counts:
        conn.execute(insert(t.term_count), [{"term_id": k, "products": v} for k, v in sorted(counts.items())])

    conn.execute(
        update(t.catalog_load)
        .where(t.catalog_load.c.id == load_id)
        .values(status="succeeded", finished_at=func.now(), product_count=len(rows))
    )
    return LoadResult(load_id=load_id, products=len(rows), removed=removed)


def _replace_vocabulary(conn: Connection, vocabulary: Vocabulary, vocab_json: Mapping[str, Any]) -> None:
    conn.execute(delete(t.term_synonym))
    conn.execute(delete(t.group_member))
    conn.execute(delete(t.term))
    terms = list(vocabulary.terms.values())
    conn.execute(
        insert(t.term),
        [
            {
                "id": term.id,
                "kind": term.kind,
                "name": term.name,
                "synonyms": list(term.synonyms),
                "rationale": term.rationale,
                "position": i,
            }
            for i, term in enumerate(terms)
        ],
    )
    synonyms: dict[str, str] = {}
    for term in terms:
        for name in (term.name, *term.synonyms):
            key = normalize(name)
            if key:
                synonyms.setdefault(key, term.id)
    conn.execute(insert(t.term_synonym), [{"normalized": k, "term_id": v} for k, v in synonyms.items()])
    members = [
        {"group_id": term.id, "ingredient_id": m, "position": i}
        for term in terms
        if term.kind == "group"
        for i, m in enumerate(term.members)
    ]
    if members:
        conn.execute(insert(t.group_member), members)


def _product_row(p: Product, composition: list[str], load_id: int) -> dict[str, Any]:
    d = p.data
    n = d.nutrition
    return {
        "id": d.id,
        "gtin": d.gtin,
        "name": d.name,
        "brand": d.brand,
        "category": d.category,
        "net_qty_value": d.net_quantity.value,
        "net_qty_unit": d.net_quantity.unit,
        "nutrition_basis": n.basis,
        "energy_kcal": n.energy_kcal,
        "protein_g": n.protein_g,
        "carbs_g": n.carbs_g,
        "total_sugars_g": n.total_sugars_g,
        "fat_g": n.fat_g,
        "sat_fat_g": n.sat_fat_g,
        "sodium_mg": n.sodium_mg,
        "added_sugars_g": n.added_sugars_g,
        "trans_fat_g": n.trans_fat_g,
        "fibre_g": n.fibre_g,
        "cholesterol_mg": n.cholesterol_mg,
        "ingredients": [e.to_json() for e in p.ingredients],
        "composition": composition,
        "notes": d.notes,
        "provenance_source": d.provenance.source if d.provenance else None,
        "provenance_url": d.provenance.url if d.provenance else None,
        "fetched_at": d.provenance.fetched_at if d.provenance else None,
        "load_id": load_id,
    }


def product_count(engine: Engine) -> int:
    with engine.connect() as conn:
        return conn.execute(select(func.count()).select_from(t.product)).scalar_one()


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--source", choices=sorted(SOURCES), default="sample")
    args = parser.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    try:
        result = load_catalog(loader_engine(), SOURCES[args.source](), args.source)
    except CatalogInvalid as e:
        log.error("Catalog is invalid; nothing was loaded.")
        for err in e.errors:
            log.error("  %s", err.message)
        return 1
    log.info(
        "Loaded %d products from %s (load %d, %d removed).",
        result.products,
        args.source,
        result.load_id,
        result.removed,
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
