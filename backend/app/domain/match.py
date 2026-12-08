"""Composition and the include/exclude predicate. Mirrors src/domain/match.ts.

In the running API, filtering is done in SQL on the stored composition; this module
computes that composition at load time and is the reference the SQL is tested against.
"""

from __future__ import annotations

from collections.abc import Iterable, Sequence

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
