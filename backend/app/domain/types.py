"""Domain types (see src/domain/types.ts)."""

from __future__ import annotations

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


@dataclass
class Vocabulary:
    terms: dict[TermId, Term]
    ingredient_lookup: dict[str, TermId]
    """Normalised ingredient name or synonym → ingredient id (groups excluded)."""
    groups_of: dict[TermId, list[TermId]]
    """Ingredient id → ids of the groups it belongs to."""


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
