"""Curated corrections keyed by barcode (catalog-ingestion, "Curated overrides survive refreshes").

`src/data/curation/overrides/<gtin>.json` holds any of:
- `name`, `brand`, `category`, `netQuantity`, `notes`: replace the mapped value;
- `ingredients`: replace the whole ingredient list (entries `{text, id?, contains?}`; `id` is an explicit
  vocabulary term that wins over every other way of resolving the entry);
- `ingredientFixes`: `[{match, text?, id?}]`, applied to every entry, at any depth, whose normalised text
  equals `match`. Fixes survive refreshes even when OFF reorders or re-parses the rest of the label.

Overrides are applied after mapping and before resolution, on every load. An override whose barcode is not
in the extract is an orphan: it is reported, not applied.
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping
from dataclasses import replace
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from app.domain.normalize import normalize_label_text
from app.ingest.off_map import MappedProduct, OffEntry, clean_text
from app.settings import REPO_ROOT

OVERRIDES_DIR = REPO_ROOT / "src" / "data" / "curation" / "overrides"


class _Strict(BaseModel):
    model_config = ConfigDict(extra="forbid")


class EntryOverride(_Strict):
    text: str = Field(min_length=1)
    id: str | None = None
    contains: list[EntryOverride] = Field(default_factory=list)


class IngredientFix(_Strict):
    match: str = Field(min_length=1)
    text: str | None = None
    id: str | None = None


class Quantity(_Strict):
    value: float = Field(gt=0)
    unit: Literal["g", "ml", "pieces"]


class Override(_Strict):
    comment: str | None = Field(default=None, alias="$comment")
    name: str | None = None
    brand: str | None = None
    category: str | None = None
    netQuantity: Quantity | None = None  # JSON field names are camelCase
    notes: str | None = None
    ingredients: list[EntryOverride] | None = None
    ingredientFixes: list[IngredientFix] = Field(default_factory=list)


def load_overrides(directory: Path = OVERRIDES_DIR) -> dict[str, Override]:
    """Every `<gtin>.json` in the directory. A malformed file stops the run, naming the file."""
    out: dict[str, Override] = {}
    for path in sorted(directory.glob("*.json")) if directory.exists() else ():
        try:
            out[path.stem] = Override.model_validate_json(path.read_text())
        except ValueError as e:
            raise ValueError(f"{path}: {e}") from e
    return out


def _entries(items: Iterable[EntryOverride]) -> list[OffEntry]:
    return [OffEntry(text=i.text, explicit_id=i.id, contains=_entries(i.contains)) for i in items]


def _fix(entries: list[OffEntry], fixes: Mapping[str, IngredientFix]) -> list[OffEntry]:
    out: list[OffEntry] = []
    for e in entries:
        fix = fixes.get(normalize_label_text(e.text))
        out.append(
            replace(
                e,
                text=fix.text if fix and fix.text else e.text,
                explicit_id=fix.id if fix and fix.id else e.explicit_id,
                contains=_fix(e.contains, fixes),
            )
        )
    return out


def apply_override(product: MappedProduct, override: Override) -> MappedProduct:
    entries = _entries(override.ingredients) if override.ingredients is not None else product.entries
    if entries is not None and override.ingredientFixes:
        # `match` is compared after the same clean-up as label text, so "lodised salt" still matches once the
        # mapper has corrected the OCR slip.
        entries = _fix(entries, {normalize_label_text(clean_text(f.match)): f for f in override.ingredientFixes})
    q = override.netQuantity
    return replace(
        product,
        name=override.name or product.name,
        brand=override.brand or product.brand,
        category=override.category or product.category,
        net_quantity=(q.value, q.unit) if q else product.net_quantity,
        notes=override.notes or product.notes,
        entries=entries,
    )


def apply_overrides(products: dict[str, MappedProduct], overrides: Mapping[str, Override]) -> list[str]:
    """Apply in place, by barcode. Returns the orphan barcodes (sorted)."""
    orphans: list[str] = []
    for gtin, override in overrides.items():
        if gtin in products:
            products[gtin] = apply_override(products[gtin], override)
        else:
            orphans.append(gtin)
    return sorted(orphans)
