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
    """As printed on the label."""
    id: str | None
    """The canonical ingredient, or null when the entry is not recognised."""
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


LabelStatus = Literal["complete", "partial", "missing"]
DietValue = Literal["yes", "no", "unknown"]


class Diets(Model):
    vegetarian: DietValue
    eggetarian: DietValue
    vegan: DietValue
    jain: DietValue


class Reason(Model):
    """One reason a product was recommended or suggested; `text` is ready to show, the rest is for checking."""

    kind: Literal["diet", "avoid", "prefer", "limit", "goal-met", "goal-missed"]
    text: str
    term_id: str | None = None
    goal: str | None = None
    value: float | None = None
    """This product's value, per 100 g or 100 ml (see `basis`)."""
    other_value: float | None = None
    """For an alternative: the viewed product's value."""
    unit: str | None = None
    basis: Literal["100g", "100ml"] | None = None


class Recommendation(Model):
    score: int
    reasons: list[Reason]


class BrokenRule(Model):
    kind: Literal["label", "diet", "avoid-ingredient", "avoid-text", "avoid-allergen", "avoid-trace"]
    text: str
    term_id: str | None = None


class Fit(Model):
    """How the product fits the profile's hard rules (only with a profile that has preferences)."""

    eligible: bool
    broken_rules: list[BrokenRule]


class Product(Model):
    id: str
    name: str
    brand: str
    """"Unknown brand" when the source gives none."""
    category: str
    """"Other" when the source category maps to none of ours."""
    net_quantity: NetQuantity | None
    gtin: str | None
    provenance: Provenance | None
    ingredients: list[IngredientEntry]
    nutrition: Nutrition
    offers: list[Offer]
    notes: str | None
    composition: list[str]
    """Every recognised ingredient id (including sub-ingredients) plus the groups they belong to."""
    label_status: LabelStatus
    """complete: every entry recognised; partial: some entry not recognised; missing: no ingredient list."""
    nutrition_complete: bool
    """All seven core nutrients are known."""
    allergens: list[str]
    """Declared allergens, as vocabulary terms (with their groups)."""
    traces: list[str]
    """"May contain", as vocabulary terms (with their groups). Never part of the composition."""
    diets: Diets
    nova_group: int | None
    """NOVA processing group 1-4, or null when unknown."""
    shelves: list[str] = []
    """The shop-by shelves the product is on (GET /shelves), in shelf order."""
    diet_marks: list[str] = []
    """Diet marks printed on the pack: "vegetarian" (green dot), "non-vegetarian" (brown dot), "vegan"."""
    recommendation: Recommendation | None = None
    """Score and reasons, in recommended order and in alternatives."""
    fit: Fit | None = None
    """On product detail, when the request carries a profile token with preferences."""


class ProductPage(Model):
    items: list[Product]
    total: int
    limit: int
    offset: int
    next_offset: int | None
    ignored_terms: list[str]
    """Requested term ids that are not in the vocabulary; they were not applied."""
    left_out: int | None = None
    """In recommended order: matching products left out because they break the profile's hard rules."""
    ignored_shelf: str | None = None
    """The requested shelf id when it is not a shelf; it was not applied."""
    left_out_nutrition: int | None = None
    """With nutrient thresholds: products that pass every other filter but do not state a filtered nutrient
    (in recommended order, counted among eligible products only). Absent without thresholds."""


class Alternatives(Model):
    items: list[Product]
    """At most five, eligible, same category, ordered by score; each with comparison reasons."""
    viewed_eligible: bool
    viewed_score: int | None
    """The viewed product's score when it is eligible."""


class VocabularyIngredient(Model):
    id: str
    name: str
    synonyms: list[str]
    counts_as: list[str] = []
    """Plainer ingredients this one also counts as, with their groups: "Hydrogenated palm oil" is palm oil too."""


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


class ShelfInfo(Model):
    id: str
    name: str
    products: int
    """Products on the shelf."""
    complete: int
    """Of those, products whose label status is complete."""


class ShelvesResponse(Model):
    shelves: list[ShelfInfo]
    """In the curated order (src/data/curation/shelves.json)."""
