"""Domain types (see src/domain/types.ts)."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field
from typing import Literal

TermId = str
TermKind = Literal["ingredient", "group"]


@dataclass(frozen=True)
class Term:
    id: TermId
    name: str
    kind: TermKind
    synonyms: tuple[str, ...] = ()
    members: tuple[TermId, ...] = ()
    rationale: str | None = None
    off_ids: tuple[str, ...] = ()
    """Open Food Facts ingredient-taxonomy ids that mean this ingredient (e.g. "en:palm-olein")."""
    off_allergen_ids: tuple[str, ...] = ()
    """Open Food Facts allergen tags that mean this term (e.g. "en:milk")."""
    diet_origin: Mapping[str, str] = field(default_factory=dict)
    """Diets ("vegetarian", "vegan") this ingredient may rule out, as "no" (always) or "maybe". Set for additives
    and for hand-written foods whose recipe or source varies."""
    counts_as: tuple[TermId, ...] = ()
    """Plainer ingredients this one also counts as: "Hydrogenated palm oil" is palm oil too."""
    hand_written: bool = False
    """A hand-written term (chocolate, noodles, taurine): its diet origin counts only when the label lists no
    parts, and a plant word in its name does not clear it ("vegetable seasoning" may still contain milk)."""


@dataclass
class Vocabulary:
    terms: dict[TermId, Term]
    ingredient_lookup: dict[str, TermId]
    """Normalised ingredient name or synonym → ingredient id (groups excluded)."""
    groups_of: dict[TermId, list[TermId]]
    """Ingredient id → ids of the groups it belongs to, and of the ingredients it also counts as (`countsAs`)."""
    off_lookup: dict[str, TermId] = field(default_factory=dict)
    """OFF ingredient-taxonomy id → ingredient id."""
    off_allergen_lookup: dict[str, TermId] = field(default_factory=dict)
    """OFF allergen tag → term id (ingredient or group)."""
    off_stop_list: frozenset[str] = frozenset()
    """Broad OFF taxonomy parents never used to resolve an entry."""


@dataclass
class CatalogError:
    message: str
    product_id: str | None = None


@dataclass
class IngredientEntry:
    text: str
    id: TermId
    contains: list[IngredientEntry] = field(default_factory=list)

    def to_json(self) -> dict[str, object]:
        return {"text": self.text, "id": self.id, "contains": [c.to_json() for c in self.contains]}
