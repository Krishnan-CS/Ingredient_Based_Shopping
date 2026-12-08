"""Catalog validation. Mirrors src/domain/catalog.ts: invalid products are reported and left out, never raised."""

from __future__ import annotations

import re
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from typing import Annotated, Any, Literal

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, ValidationError, field_validator
from pydantic.alias_generators import to_camel

from .normalize import normalize_label_text
from .types import CatalogError, IngredientEntry, Vocabulary
from .vocabulary import build_vocabulary

NonNeg = Annotated[float, Field(ge=0)]
OptNutrient = Annotated[float | None, Field(ge=0)]
Text = Annotated[str, StringConstraints(min_length=1)]


class _Model(BaseModel):
    model_config = ConfigDict(alias_generator=to_camel, populate_by_name=True, extra="ignore")


class IngredientEntryIn(_Model):
    text: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1)]
    id: Text | None = None
    contains: list[IngredientEntryIn] | None = None


class Nutrition(_Model):
    basis: Literal["100g", "100ml"]
    energy_kcal: NonNeg
    protein_g: NonNeg
    carbs_g: NonNeg
    total_sugars_g: NonNeg
    fat_g: NonNeg
    sat_fat_g: NonNeg
    sodium_mg: NonNeg
    added_sugars_g: OptNutrient = None
    trans_fat_g: OptNutrient = None
    fibre_g: OptNutrient = None
    cholesterol_mg: OptNutrient = None


class Offer(_Model):
    source: Text
    price_inr: NonNeg
    mrp_inr: NonNeg | None = None
    url: str | None = None
    available: bool | None = None
    updated_at: str | None = None


class NetQuantity(_Model):
    value: Annotated[float, Field(gt=0)]
    unit: Literal["g", "ml", "pieces"]


class Provenance(_Model):
    source: Text
    url: Annotated[str, StringConstraints(pattern=r"^https?://")]
    fetched_at: Text


class ProductIn(_Model):
    id: Text
    name: Text
    brand: Text
    category: Text
    net_quantity: NetQuantity
    gtin: Annotated[str, StringConstraints(pattern=r"^\d{8,14}$")] | None = None
    provenance: Provenance | None = None
    ingredients: list[IngredientEntryIn]
    nutrition: Nutrition
    offers: list[Offer] = Field(default_factory=list)
    notes: str | None = None

    @field_validator("ingredients")
    @classmethod
    def _non_empty(cls, v: list[IngredientEntryIn]) -> list[IngredientEntryIn]:
        if not v:
            raise ValueError("has an empty ingredient list")
        return v


@dataclass
class Product:
    """A validated product: every ingredient entry resolved."""

    data: ProductIn
    ingredients: list[IngredientEntry]

    @property
    def id(self) -> str:
        return self.data.id


@dataclass
class ValidatedCatalog:
    products: list[Product]
    vocabulary: Vocabulary
    errors: list[CatalogError] = field(default_factory=list)


def validate_catalog(raw: Mapping[str, Any]) -> ValidatedCatalog:
    vocabulary, errors = build_vocabulary(raw["vocabulary"])
    products: list[Product] = []
    seen: set[str] = set()

    for index, raw_product in enumerate(raw["products"]):
        fallback_id = _id_of(raw_product) or f"#{index}"
        try:
            p = ProductIn.model_validate(raw_product)
        except ValidationError as e:
            for issue in e.errors():
                path = ".".join(str(part) for part in issue["loc"])
                msg = issue["msg"].removeprefix("Value error, ")
                errors.append(CatalogError(f"{fallback_id}: {path + ' ' if path else ''}{msg}", fallback_id))
            continue
        if p.id in seen:
            errors.append(CatalogError(f'Duplicate product id "{p.id}"', p.id))
            continue
        seen.add(p.id)

        unresolved: list[str] = []
        ingredients = _resolve_entries(p.ingredients, vocabulary, unresolved)
        if unresolved:
            errors.extend(CatalogError(f'{p.id}: unresolved ingredient "{t}"', p.id) for t in unresolved)
            continue
        products.append(Product(data=p, ingredients=ingredients))

    return ValidatedCatalog(products=products, vocabulary=vocabulary, errors=errors)


def _id_of(raw: object) -> str | None:
    if isinstance(raw, Mapping):
        value = raw.get("id")  # type: ignore[union-attr]
        if isinstance(value, str):
            return value
    return None


_HEAD = re.compile(r"[(\[{:]")


def _resolve_entries(
    entries: Sequence[IngredientEntryIn], vocabulary: Vocabulary, unresolved: list[str]
) -> list[IngredientEntry]:
    out: list[IngredientEntry] = []
    for entry in entries:
        term_id: str | None = None
        if entry.id is not None:
            term = vocabulary.terms.get(entry.id)
            if term is not None and term.kind == "ingredient":
                term_id = term.id
        else:
            term_id = vocabulary.ingredient_lookup.get(normalize_label_text(entry.text))
            # A compound such as "Mixed Fruit Pulp (papaya, mango)" is named by its head;
            # its parts are resolved separately as sub-ingredients.
            if term_id is None and entry.contains:
                head = _HEAD.split(entry.text, maxsplit=1)[0]
                term_id = vocabulary.ingredient_lookup.get(normalize_label_text(head))
        if term_id is None:
            unresolved.append(f'{entry.text}" (id "{entry.id}' if entry.id is not None else entry.text)
        out.append(
            IngredientEntry(
                text=entry.text,
                id=term_id or "",
                contains=_resolve_entries(entry.contains or [], vocabulary, unresolved),
            )
        )
    return out
