"""Build the rows to load, from the bundled sample or from an India snapshot (design.md, decision 2).

    snapshot → map → apply overrides → resolve → derive → validate → (load.py) one-transaction load

Everything here is pure: it reads files but never the database, so the same snapshot and curation files
always give the same rows.
"""

from __future__ import annotations

import json
import os
from collections import Counter
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import duckdb

from app.domain.catalog import Product, validate_catalog
from app.domain.shelves import assign_shelves, load_shelves
from app.domain.types import CatalogError, IngredientEntry, Vocabulary
from app.domain.vocabulary import build_vocabulary
from app.ingest.categories import NON_FOOD, load_category_map
from app.ingest.derive import Derived, TextMatcher, derive
from app.ingest.off_export import TAXONOMY_FILE, raw_dir
from app.ingest.off_map import MappedProduct, Skipped, map_record, nutrition_complete, record_from_row
from app.ingest.overrides import apply_overrides, load_overrides
from app.ingest.resolve import ResolvedEntry, Taxonomy, load_taxonomy, resolve_entries, walk
from app.settings import REPO_ROOT

VOCABULARY_PATH = REPO_ROOT / "src" / "data" / "vocabulary.json"


class VocabularyInvalid(Exception):
    def __init__(self, errors: list[CatalogError]):
        self.errors = errors
        super().__init__(f"{len(errors)} vocabulary error(s): " + "; ".join(e.message for e in errors[:5]))


@dataclass
class ProductRecord:
    """One product, ready to load."""

    id: str
    gtin: str | None
    name: str
    brand: str | None
    category: str | None
    net_quantity: tuple[float, str] | None
    nutrition: dict[str, Any]
    entries: list[ResolvedEntry] | None
    derived: Derived
    notes: str | None = None
    provenance: tuple[str, str, str] | None = None
    """(source, url, fetched at)."""
    off_categories: list[str] = field(default_factory=list)
    nova_group: int | None = None
    popularity: int | None = None
    offers: list[dict[str, Any]] = field(default_factory=list)
    shelves: list[str] = field(default_factory=list)
    """Shelf ids (spec: shelves), in shelf order."""
    diet_marks: list[str] = field(default_factory=list)
    """Diet marks on the pack (product-catalog, "Diet marks on the pack")."""

    @property
    def nutrition_complete(self) -> bool:
        return nutrition_complete(self.nutrition)

    def ingredients_json(self) -> list[dict[str, Any]]:
        return [_entry_json(e) for e in self.entries or ()]


def _entry_json(e: ResolvedEntry) -> dict[str, Any]:
    return {"text": e.text, "id": e.id, "contains": [_entry_json(c) for c in e.contains]}


@dataclass
class Build:
    """The result of the build stage: rows plus everything the run summary and coverage report need."""

    source: str
    records: list[ProductRecord]
    vocabulary: Vocabulary
    vocab_json: Mapping[str, Any]
    snapshot: str | None = None
    extract_counts: dict[str, int] = field(default_factory=dict)
    skipped: Counter[str] = field(default_factory=Counter)
    orphan_overrides: list[str] = field(default_factory=list)
    dropped_fragments: int = 0
    """Parser fragments ("ii", "Rt", the INS footnote) left out of ingredient lists."""


def load_vocabulary(path: Path = VOCABULARY_PATH) -> tuple[Vocabulary, dict[str, Any]]:
    raw = json.loads(path.read_text())
    vocabulary, errors = build_vocabulary(raw)
    if errors:
        raise VocabularyInvalid(errors)  # a broken vocabulary stops the run
    return vocabulary, raw


# ---------------------------------------------------------------------------
# The bundled sample (strictly validated: every sample product must be fully recognised)


def _from_domain(entries: Sequence[IngredientEntry]) -> list[ResolvedEntry]:
    return [ResolvedEntry(text=e.text, id=e.id or None, contains=_from_domain(e.contains)) for e in entries]


def build_sample(raw: Mapping[str, Any]) -> Build:
    from app.ingest.load import CatalogInvalid  # avoid an import cycle

    validated = validate_catalog(raw)
    if validated.errors:
        raise CatalogInvalid(validated.errors)
    vocabulary = validated.vocabulary
    matcher = TextMatcher(vocabulary)
    records = [_sample_record(p, vocabulary, matcher) for p in validated.products]
    return Build("sample", records, vocabulary, raw["vocabulary"])


def _sample_record(p: Product, vocabulary: Vocabulary, matcher: TextMatcher) -> ProductRecord:
    d = p.data
    n = d.nutrition
    nutrition = {
        "basis": n.basis,
        "energyKcal": n.energy_kcal,
        "proteinG": n.protein_g,
        "carbsG": n.carbs_g,
        "totalSugarsG": n.total_sugars_g,
        "fatG": n.fat_g,
        "satFatG": n.sat_fat_g,
        "sodiumMg": n.sodium_mg,
        "addedSugarsG": n.added_sugars_g,
        "transFatG": n.trans_fat_g,
        "fibreG": n.fibre_g,
        "cholesterolMg": n.cholesterol_mg,
    }
    entries = _from_domain(p.ingredients)
    return ProductRecord(
        id=d.id,
        gtin=d.gtin,
        name=d.name,
        brand=d.brand,
        category=d.category,
        net_quantity=(d.net_quantity.value, d.net_quantity.unit),
        nutrition=nutrition,
        entries=entries,
        derived=derive(entries, nutrition, (), (), (), vocabulary, matcher),
        shelves=assign_shelves(d.name, (), load_shelves()),
        notes=d.notes,
        provenance=(d.provenance.source, d.provenance.url, d.provenance.fetched_at) if d.provenance else None,
        offers=[
            {
                "source": o.source,
                "price_inr": o.price_inr,
                "mrp_inr": o.mrp_inr,
                "url": o.url,
                "available": o.available,
                "updated_at": o.updated_at,
            }
            for o in d.offers
        ],
    )


# ---------------------------------------------------------------------------
# An India snapshot


def snapshot_dir(date: str) -> Path:
    path = raw_dir() / date
    if not (path / "india.parquet").exists():
        raise FileNotFoundError(f"No India snapshot at {path}: run `python -m app.ingest.off_export extract` first")
    return path


def latest_snapshot_date() -> str | None:
    dates = sorted(p.parent.name for p in raw_dir().glob("*/india.parquet"))
    return dates[-1] if dates else None


def read_rows(path: Path) -> Iterable[dict[str, Any]]:
    con = duckdb.connect()
    result = con.execute("SELECT * FROM read_parquet(?) ORDER BY code", [str(path)])
    columns = [c[0] for c in result.description or ()]
    while batch := result.fetchmany(2000):
        for row in batch:
            yield dict(zip(columns, row, strict=True))


def build_snapshot(
    directory: Path,
    vocabulary: Vocabulary,
    vocab_json: Mapping[str, Any],
    overrides_dir: Path | None = None,
    category_map: Path | None = None,
) -> Build:
    meta = json.loads((directory / "meta.json").read_text())
    fetched_at = str(meta.get("exportedAt") or directory.name)[:10]
    taxonomy: Taxonomy = load_taxonomy(directory / TAXONOMY_FILE) if (directory / TAXONOMY_FILE).exists() else {}
    rules = load_category_map(category_map) if category_map else load_category_map()
    overrides = load_overrides(overrides_dir) if overrides_dir else load_overrides()

    build = Build("off-india", [], vocabulary, vocab_json, snapshot=directory.name)
    counts = meta.get("counts") or {}
    build.extract_counts = {k: int(v) for k, v in counts.items()}
    if counts.get("obsolete"):
        build.skipped["obsolete"] = int(counts["obsolete"])

    mapped: dict[str, MappedProduct] = {}
    for row in read_rows(directory / "india.parquet"):
        result = map_record(record_from_row(row), fetched_at, rules)
        if isinstance(result, Skipped):
            build.skipped[result.reason] += 1
        elif not result.gtin.strip():
            build.skipped["no-id"] += 1
        elif result.gtin in mapped:
            build.skipped["duplicate-id"] += 1
        else:
            mapped[result.gtin] = result
            build.dropped_fragments += result.dropped_fragments
    build.orphan_overrides = apply_overrides(mapped, overrides)

    matcher = TextMatcher(vocabulary)
    shelves = load_shelves()
    for p in mapped.values():
        entries = resolve_entries(p.entries, vocabulary, taxonomy) if p.entries is not None else None
        build.records.append(
            ProductRecord(
                id=p.id,
                gtin=p.gtin,
                name=p.name,
                brand=p.brand,
                category=p.category,
                net_quantity=p.net_quantity,
                nutrition=p.nutrition,
                entries=entries,
                derived=derive(
                    entries, p.nutrition, p.allergens, p.traces, p.analysis, vocabulary, matcher, p.diet_marks
                ),
                notes=p.notes,
                provenance=("openfoodfacts", p.url, p.fetched_at),
                off_categories=p.off_categories,
                nova_group=p.nova_group,
                popularity=p.popularity,
                shelves=assign_shelves(p.name, p.off_categories, shelves),
                diet_marks=p.diet_marks,
            )
        )
    return build


# ---------------------------------------------------------------------------
# Run summary and coverage report (catalog-ingestion, "Run summary" and "Ingredient coverage report")


def summarise(build: Build, top: int | None = None) -> dict[str, Any]:
    # Non-food products are loaded but left out of every coverage figure: they are not what the vocabulary is for.
    records = [r for r in build.records if r.category != NON_FOOD]
    statuses = Counter(r.derived.label_status for r in records)
    entries = [e for r in records for e in walk(r.entries or ())]
    recognised = sum(1 for e in entries if e.id is not None)
    texts: dict[str, Counter[str]] = {}
    text_products: Counter[str] = Counter()
    off_ids: Counter[str] = Counter()
    allergen_tags: Counter[str] = Counter()
    for r in records:
        seen_text: set[str] = set()
        seen_ids: set[str] = set()
        for u in r.derived.unrecognised:
            text = str(u["text"])
            key = " ".join(text.lower().split())
            texts.setdefault(key, Counter())[text] += 1
            seen_text.add(key)
            if u.get("offId"):
                seen_ids.add(str(u["offId"]))
        text_products.update(seen_text)
        off_ids.update(seen_ids)
        allergen_tags.update(set(r.derived.unmapped_allergen_tags))

    def ranked(counter: Counter[str], label: str) -> list[dict[str, Any]]:
        items = sorted(counter.items(), key=lambda kv: (-kv[1], kv[0]))
        return [{label: k, "products": v} for k, v in items[:top]]

    unrecognised_texts = [
        {"text": texts[row["key"]].most_common(1)[0][0], "products": row["products"]}
        for row in ranked(text_products, "key")
    ]
    disagreements = sorted(r.gtin or r.id for r in records if r.derived.diet_disagreements)
    on_shelf = Counter(s for r in records for s in r.shelves)
    complete_on_shelf = Counter(s for r in records if r.derived.label_status == "complete" for s in r.shelves)
    return {
        "source": build.source,
        "snapshot": build.snapshot,
        "extract": build.extract_counts,
        "skipped": dict(sorted(build.skipped.items())),
        "loaded": len(build.records),
        "nonFood": len(build.records) - len(records),
        "labelStatus": {s: statuses.get(s, 0) for s in ("complete", "partial", "missing")},
        "nutritionComplete": sum(1 for r in records if r.nutrition_complete),
        "ingredientEntries": len(entries),
        "droppedFragments": build.dropped_fragments,
        "recognisedEntries": recognised,
        "recognisedShare": round(recognised / len(entries), 4) if entries else None,
        "resolvedVia": dict(
            sorted(Counter(e.via or ("unrecognised" if e.id is None else "curated") for e in entries).items())
        ),
        "orphanOverrides": build.orphan_overrides,
        "dietDisagreements": {"products": len(disagreements), "gtins": disagreements[:top]},
        "shelves": {s.id: {"products": on_shelf[s.id], "complete": complete_on_shelf[s.id]} for s in load_shelves()},
        "dietMarks": dict(sorted(Counter(m for r in records for m in r.diet_marks).items())),
        "unrecognisedTexts": unrecognised_texts,
        "unmappedOffIds": ranked(off_ids, "offId"),
        "unmappedAllergenTags": ranked(allergen_tags, "tag"),
    }


def report_dir() -> Path:
    return Path(os.environ.get("REPORT_DIR") or REPO_ROOT / "data" / "reports")
