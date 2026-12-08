"""Composition and the include/exclude predicate. Mirrors src/domain/match.ts.

In the running API, filtering is done in SQL on the stored composition; this module
computes that composition at load time and is the reference the SQL is tested against.
"""

from __future__ import annotations

from collections.abc import Collection, Iterable, Mapping, Sequence
from typing import Literal

from .types import IngredientEntry, TermId, Vocabulary


def _collect(entries: Iterable[IngredientEntry], into: set[TermId]) -> None:
    for e in entries:
        into.add(e.id)
        _collect(e.contains, into)


def composition_of(ingredients: Sequence[IngredientEntry], vocabulary: Vocabulary) -> set[TermId]:
    """Every ingredient id (including nested sub-ingredients) plus every group they belong to."""
    comp: set[TermId] = set()
    _collect(ingredients, comp)
    for term_id in list(comp):
        comp.update(vocabulary.groups_of.get(term_id, []))
    return comp


def matches(composition: set[TermId], include: Sequence[TermId], exclude: Sequence[TermId]) -> bool:
    """Contains every included term and none of the excluded terms."""
    return all(t in composition for t in include) and not any(t in composition for t in exclude)


def passes_filters(
    composition: Collection[TermId],
    text_hits: Collection[TermId],
    label_status: str,
    include: Sequence[TermId],
    exclude: Sequence[TermId],
    complete_only: bool = False,
) -> bool:
    """The include/exclude rule on incomplete labels (mirrors ingredientPredicate in src/domain/match.ts and
    the SQL in app/api/catalog.py): containment uses recognised ingredients only; a missing label never passes a
    non-empty filter; an excluded term in unrecognised text fails the product; complete_only hides the rest."""
    if (include or exclude) and label_status == "missing":
        return False
    if complete_only and label_status != "complete":
        return False
    return all(t in composition for t in include) and not any(t in composition or t in text_hits for t in exclude)


# Nutrient thresholds (ingredient-search, "Nutrient thresholds"). Parameter name → (nutrition key, bound kind).
# Values are per 100 g, or per 100 ml for drinks; sodium is in mg, the rest in g. The same names are used in
# the API, the URL and src/domain/match.ts.
NUTRIENT_BOUNDS: Mapping[str, tuple[str, Literal["min", "max"]]] = {
    "protein_min": ("proteinG", "min"),
    "fibre_min": ("fibreG", "min"),
    "sugar_max": ("totalSugarsG", "max"),
    "added_sugar_max": ("addedSugarsG", "max"),
    "sodium_max": ("sodiumMg", "max"),
    "satfat_max": ("satFatG", "max"),
}


def _meets(value: float, bound: float, kind: Literal["min", "max"]) -> bool:
    return value >= bound if kind == "min" else value <= bound


def passes_nutrients(nutrition: Mapping[str, float | None], bounds: Mapping[str, float]) -> bool:
    """Every bounded nutrient is stated and within its bound: an unstated nutrient never passes."""
    for param, bound in bounds.items():
        key, kind = NUTRIENT_BOUNDS[param]
        value = nutrition.get(key)
        if value is None or not _meets(value, bound, kind):
            return False
    return True


def left_out_for_nutrition(nutrition: Mapping[str, float | None], bounds: Mapping[str, float]) -> bool:
    """Fails the bounds only because a bounded nutrient is not stated: every stated one is within its bound."""
    missing = False
    for param, bound in bounds.items():
        key, kind = NUTRIENT_BOUNDS[param]
        value = nutrition.get(key)
        if value is None:
            missing = True
        elif not _meets(value, bound, kind):
            return False
    return missing
