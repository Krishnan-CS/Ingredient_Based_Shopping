"""Response models. JSON uses camelCase, matching the frontend's domain types (src/domain/types.ts)."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict
from pydantic.alias_generators import to_camel


class Model(BaseModel):
    model_config = ConfigDict(alias_generator=to_camel, populate_by_name=True, serialize_by_alias=True)


class NetQuantity(Model):
    value: float
    unit: Literal["g", "ml", "pieces"]


class Provenance(Model):
    source: str
    url: str
    fetched_at: str


class IngredientEntry(Model):
    text: str
    id: str
    contains: list[IngredientEntry]


class Nutrition(Model):
    """Per 100 g or 100 ml. null means unknown, never 0."""

    basis: Literal["100g", "100ml"]
    energy_kcal: float | None
    protein_g: float | None
    carbs_g: float | None
    total_sugars_g: float | None
    fat_g: float | None
    sat_fat_g: float | None
    sodium_mg: float | None
    added_sugars_g: float | None
    trans_fat_g: float | None
    fibre_g: float | None
    cholesterol_mg: float | None


class Offer(Model):
    source: str
    price_inr: float
    mrp_inr: float | None
    url: str | None
    available: bool | None
    updated_at: str | None


class Product(Model):
    id: str
    name: str
    brand: str
    category: str
    net_quantity: NetQuantity
    gtin: str | None
    provenance: Provenance | None
    ingredients: list[IngredientEntry]
    nutrition: Nutrition
    offers: list[Offer]
    notes: str | None
    composition: list[str]
    """Every ingredient id (including sub-ingredients) plus the groups they belong to."""


class ProductPage(Model):
    items: list[Product]
    total: int
    limit: int
    offset: int
    next_offset: int | None
    ignored_terms: list[str]
    """Requested term ids that are not in the vocabulary; they were not applied."""


class VocabularyIngredient(Model):
    id: str
    name: str
    synonyms: list[str]


class VocabularyGroup(Model):
    id: str
    name: str
    synonyms: list[str]
    members: list[str]
    rationale: str | None


class VocabularyResponse(Model):
    ingredients: list[VocabularyIngredient]
    groups: list[VocabularyGroup]
    counts: dict[str, int]
    """How many catalog products contain each term; terms in no product are absent."""
