"""Load a catalog into the serving database.

    python -m app.ingest.load --source sample
    python -m app.ingest.load --source off-india [--snapshot 2026-12-08]   # default: the latest snapshot

Rows are built first (pipeline.py): nothing touches the database until every product is mapped, resolved
and validated, and a broken vocabulary or sample stops the run with nothing loaded. Then one transaction:
COPY into staging tables, replace the vocabulary, upsert products by id, delete products no longer present,
replace offers, product features and term counts, and record the run (with its summary) in
catalog.catalog_load. A failed load leaves the previous catalog served. Preference profiles (schema
userdata) are never touched. The run summary is printed, and the full coverage report is written to
data/reports/coverage-<source>-<snapshot>.json.
"""

from __future__ import annotations

import argparse
import json
import logging
import sys
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from typing import Any

from psycopg.types.json import Jsonb
from sqlalchemy import Connection, Engine, delete, func, insert, select, text, update

from app.db import tables as t
from app.db.engine import loader_engine
from app.domain.types import CatalogError, Vocabulary
from app.domain.vocabulary import name_table
from app.ingest.derive import GOALS
from app.ingest.pipeline import (
    Build,
    ProductRecord,
    VocabularyInvalid,
    build_sample,
    build_snapshot,
    latest_snapshot_date,
    load_vocabulary,
    report_dir,
    snapshot_dir,
    summarise,
)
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
    summary: dict[str, Any]


SOURCES = ("sample", "off-india")

# Called between stages inside the load transaction; tests use it to inject a failure part-way.
_checkpoint: Callable[[str], None] = lambda stage: None  # noqa: E731


def load_catalog(engine: Engine, raw: Mapping[str, Any], source: str = "sample") -> LoadResult:
    """Validate and load a catalog given as `{vocabulary, products}` JSON (the bundled sample)."""
    return load_build(engine, build_sample(raw))


def load_build(engine: Engine, build: Build) -> LoadResult:
    summary = summarise(build, top=50)
    with engine.begin() as conn:
        return _load(conn, build, summary)


# ---------------------------------------------------------------------------

_PRODUCT_COLUMNS = (
    "id",
    "gtin",
    "name",
    "brand",
    "category",
    "net_qty_value",
    "net_qty_unit",
    "nutrition_basis",
    "energy_kcal",
    "protein_g",
    "carbs_g",
    "total_sugars_g",
    "fat_g",
    "sat_fat_g",
    "sodium_mg",
    "added_sugars_g",
    "trans_fat_g",
    "fibre_g",
    "cholesterol_mg",
    "ingredients",
    "composition",
    "notes",
    "provenance_source",
    "provenance_url",
    "fetched_at",
    "load_id",
    "label_status",
    "nutrition_complete",
    "text_hits",
    "allergens",
    "traces",
    "off_categories",
    "diet_vegetarian",
    "diet_eggetarian",
    "diet_vegan",
    "diet_jain",
    "nova_group",
    "popularity",
    "unrecognised",
    "shelves",
    "diet_marks",
)
_NUTRIENTS = {
    "energy_kcal": "energyKcal",
    "protein_g": "proteinG",
    "carbs_g": "carbsG",
    "total_sugars_g": "totalSugarsG",
    "fat_g": "fatG",
    "sat_fat_g": "satFatG",
    "sodium_mg": "sodiumMg",
    "added_sugars_g": "addedSugarsG",
    "trans_fat_g": "transFatG",
    "fibre_g": "fibreG",
    "cholesterol_mg": "cholesterolMg",
}
_FEATURE_COLUMNS = ("product_id", "eligible_base", *(f"goal_{g.replace('-', '_')}" for g in GOALS))


def _product_row(r: ProductRecord, load_id: int) -> tuple[Any, ...]:
    d = r.derived
    source, url, fetched = r.provenance or (None, None, None)
    values: dict[str, Any] = {
        "id": r.id,
        "gtin": r.gtin,
        "name": r.name,
        "brand": r.brand,
        "category": r.category,
        "net_qty_value": r.net_quantity[0] if r.net_quantity else None,
        "net_qty_unit": r.net_quantity[1] if r.net_quantity else None,
        "nutrition_basis": r.nutrition["basis"],
        **{column: r.nutrition.get(key) for column, key in _NUTRIENTS.items()},
        "ingredients": Jsonb(r.ingredients_json()),
        "composition": d.composition,
        "notes": r.notes,
        "provenance_source": source,
        "provenance_url": url,
        "fetched_at": fetched,
        "load_id": load_id,
        "label_status": d.label_status,
        "nutrition_complete": r.nutrition_complete,
        "text_hits": d.text_hits,
        "allergens": d.allergens,
        "traces": d.traces,
        "off_categories": r.off_categories,
        **{f"diet_{diet}": value for diet, value in d.diets.items()},
        "nova_group": r.nova_group,
        "popularity": r.popularity,
        "unrecognised": Jsonb(d.unrecognised),
        "shelves": r.shelves,
        "diet_marks": r.diet_marks,
    }
    return tuple(values[c] for c in _PRODUCT_COLUMNS)


def _feature_row(r: ProductRecord) -> tuple[Any, ...]:
    return (r.id, r.derived.label_status == "complete", *(r.derived.goals[g] for g in GOALS))


def _copy(conn: Connection, table: str, columns: Sequence[str], rows: Sequence[tuple[Any, ...]]) -> None:
    cursor = conn.connection.driver_connection.cursor()  # type: ignore[union-attr]
    with cursor.copy(f"COPY {table} ({', '.join(columns)}) FROM STDIN") as copy:
        for row in rows:
            copy.write_row(row)


def _load(conn: Connection, build: Build, summary: dict[str, Any]) -> LoadResult:
    load_id = conn.execute(
        insert(t.catalog_load)
        .values(source=build.source, snapshot=build.snapshot, status="running")
        .returning(t.catalog_load.c.id)
    ).scalar_one()

    conn.execute(text("CREATE TEMP TABLE staging_product (LIKE catalog.product INCLUDING DEFAULTS) ON COMMIT DROP"))
    conn.execute(
        text("CREATE TEMP TABLE staging_features (LIKE catalog.product_features INCLUDING DEFAULTS) ON COMMIT DROP")
    )
    _copy(conn, "staging_product", _PRODUCT_COLUMNS, [_product_row(r, load_id) for r in build.records])
    _copy(conn, "staging_features", _FEATURE_COLUMNS, [_feature_row(r) for r in build.records])
    _checkpoint("staged")

    _replace_vocabulary(conn, build.vocabulary)
    _checkpoint("vocabulary")

    removed = conn.execute(
        text("DELETE FROM catalog.product WHERE id NOT IN (SELECT id FROM staging_product)")
    ).rowcount
    columns = ", ".join(_PRODUCT_COLUMNS)
    updates = ", ".join(f"{c} = EXCLUDED.{c}" for c in _PRODUCT_COLUMNS if c != "id")
    conn.execute(
        text(
            f"INSERT INTO catalog.product ({columns}) SELECT {columns} FROM staging_product "
            f"ON CONFLICT (id) DO UPDATE SET {updates}"
        )
    )
    _checkpoint("products")

    conn.execute(delete(t.product_features))
    conn.execute(
        text(f"INSERT INTO catalog.product_features SELECT {', '.join(_FEATURE_COLUMNS)} FROM staging_features")
    )

    conn.execute(delete(t.offer))
    offers = [{"product_id": r.id, "position": i, **o} for r in build.records for i, o in enumerate(r.offers)]
    if offers:
        conn.execute(insert(t.offer), offers)

    conn.execute(delete(t.term_count))
    conn.execute(
        text(
            "INSERT INTO catalog.term_count (term_id, products) "
            # Counted as a search would list them: never Non-food.
            "SELECT term, count(*) FROM catalog.product, unnest(composition) AS term "
            "WHERE category IS DISTINCT FROM 'Non-food' GROUP BY term"
        )
    )
    _checkpoint("counts")

    conn.execute(
        update(t.catalog_load)
        .where(t.catalog_load.c.id == load_id)
        .values(status="succeeded", finished_at=func.now(), product_count=len(build.records), summary=summary)
    )
    return LoadResult(load_id=load_id, products=len(build.records), removed=removed, summary=summary)


def _replace_vocabulary(conn: Connection, vocabulary: Vocabulary) -> None:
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
                "counts_as": list(term.counts_as),
            }
            for i, term in enumerate(terms)
        ],
    )
    synonyms = name_table(terms)
    conn.execute(insert(t.term_synonym), [{"normalized": k, "term_id": v} for k, v in synonyms.items()])
    members = [
        {"group_id": term.id, "ingredient_id": m, "position": i}
        for term in terms
        if term.kind == "group"
        for i, m in enumerate(term.members)
    ]
    if members:
        conn.execute(insert(t.group_member), members)


def product_count(engine: Engine) -> int:
    with engine.connect() as conn:
        return conn.execute(select(func.count()).select_from(t.product)).scalar_one()


# ---------------------------------------------------------------------------


def print_summary(summary: Mapping[str, Any], top: int = 15) -> None:
    log.info("Source: %s%s", summary["source"], f" (snapshot {summary['snapshot']})" if summary["snapshot"] else "")
    if summary["extract"]:
        log.info("Extract: %s", ", ".join(f"{k} {v}" for k, v in summary["extract"].items()))
    skipped = summary["skipped"]
    log.info("Skipped: %s", ", ".join(f"{k} {v}" for k, v in skipped.items()) if skipped else "none")
    statuses = summary["labelStatus"]
    log.info(
        "Loaded %d products: %d complete, %d partial, %d missing; %d with complete nutrition.",
        summary["loaded"],
        statuses["complete"],
        statuses["partial"],
        statuses["missing"],
        summary["nutritionComplete"],
    )
    shelves = summary.get("shelves") or {}
    if any(v["products"] for v in shelves.values()):
        log.info(
            "Shelves (products / complete labels): %s",
            ", ".join(f"{k} {v['products']}/{v['complete']}" for k, v in shelves.items()),
        )
    if summary.get("dietMarks"):
        log.info("Diet marks on packs: %s", ", ".join(f"{k} {v}" for k, v in summary["dietMarks"].items()))
    if summary["recognisedShare"] is not None:
        log.info(
            "Ingredient entries recognised: %d of %d (%.1f%%); resolved via %s.",
            summary["recognisedEntries"],
            summary["ingredientEntries"],
            100 * summary["recognisedShare"],
            ", ".join(f"{k} {v}" for k, v in summary["resolvedVia"].items()),
        )
    if summary.get("droppedFragments"):
        log.info("Parser fragments left out of ingredient lists: %d.", summary["droppedFragments"])
    if summary["orphanOverrides"]:
        log.info("Orphan overrides (barcode not in this extract): %s", ", ".join(summary["orphanOverrides"]))
    if summary["dietDisagreements"]["products"]:
        log.info("Products where OFF's analysis contradicts a diet: %d", summary["dietDisagreements"]["products"])
    if summary["unrecognisedTexts"]:
        log.info("Most common unrecognised ingredient text:")
        for row in summary["unrecognisedTexts"][:top]:
            log.info("  %6d  %s", row["products"], row["text"])


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--source", choices=SOURCES, default="sample")
    parser.add_argument("--snapshot", help="snapshot date for off-india (default: the latest)")
    args = parser.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    try:
        if args.source == "sample":
            build = build_sample(read_sample())
        else:
            date = args.snapshot or latest_snapshot_date()
            if date is None:
                parser.error("no India snapshot found: run `python -m app.ingest.off_export extract` first")
            vocabulary, vocab_json = load_vocabulary()
            build = build_snapshot(snapshot_dir(date), vocabulary, vocab_json)
    except (CatalogInvalid, VocabularyInvalid) as e:
        log.error("Catalog is invalid; nothing was loaded.")
        for err in e.errors:
            log.error("  %s", err.message)
        return 1
    except FileNotFoundError as e:
        log.error("%s", e)
        return 1

    full = summarise(build)
    report = report_dir() / f"coverage-{build.source}{'-' + build.snapshot if build.snapshot else ''}.json"
    report.parent.mkdir(parents=True, exist_ok=True)
    report.write_text(json.dumps(full, indent=2, ensure_ascii=False) + "\n")
    result = load_build(loader_engine(), build)
    print_summary(full)
    log.info(
        "Load %d finished: %d products, %d removed. Coverage report: %s",
        result.load_id,
        result.products,
        result.removed,
        report,
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
