"""Composition and the include/exclude predicate. Mirrors src/domain/match.ts.

In the running API, filtering is done in SQL on the stored composition; this module
computes that composition at load time and is the reference the SQL is tested against.
"""

from __future__ import annotations

from collections.abc import Collection, Iterable, Sequence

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
