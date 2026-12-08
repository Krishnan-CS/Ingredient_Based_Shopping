"""Vocabulary building and ingredient lookup. Mirrors src/domain/vocabulary.ts."""

from __future__ import annotations

import re
from collections.abc import Mapping
from typing import Any

from .normalize import normalize
from .types import CatalogError, Term, TermId, Vocabulary

_SLUG = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")


def build_vocabulary(data: Mapping[str, Any]) -> tuple[Vocabulary, list[CatalogError]]:
    """Build lookup structures from vocabulary JSON. Returns every problem found."""
    errors: list[CatalogError] = []
    terms: dict[TermId, Term] = {}

    def add(term: Term) -> None:
        if not _SLUG.match(term.id):
            errors.append(CatalogError(f'Vocabulary id "{term.id}" is not a lowercase-hyphenated slug'))
        if term.id in terms:
            errors.append(CatalogError(f'Vocabulary id "{term.id}" is used more than once'))
            return
        terms[term.id] = term

    for i in data.get("ingredients", []):
        add(Term(id=i["id"], name=i["name"], kind="ingredient", synonyms=tuple(i.get("synonyms") or ())))
    for g in data.get("groups", []):
        add(
            Term(
                id=g["id"],
                name=g["name"],
                kind="group",
                synonyms=tuple(g.get("synonyms") or ()),
                members=tuple(g["members"]),
                rationale=g.get("rationale"),
            )
        )

    owner: dict[str, TermId] = {}
    ingredient_lookup: dict[str, TermId] = {}
    for term in terms.values():
        for name in (term.name, *term.synonyms):
            key = normalize(name)
            if not key:
                continue
            existing = owner.get(key)
            if existing is not None and existing != term.id:
                errors.append(CatalogError(f'Synonym "{name}" maps to both "{existing}" and "{term.id}"'))
                continue
            owner[key] = term.id
            if term.kind == "ingredient":
                ingredient_lookup[key] = term.id

    groups_of: dict[TermId, list[TermId]] = {}
    for term in terms.values():
        if term.kind != "group":
            continue
        if not term.members:
            errors.append(CatalogError(f'Group "{term.id}" has no members'))
        for m in term.members:
            member = terms.get(m)
            if member is None or member.kind != "ingredient":
                errors.append(CatalogError(f'Group "{term.id}" lists "{m}", which is not a known ingredient'))
                continue
            groups_of.setdefault(m, []).append(term.id)

    return Vocabulary(terms=terms, ingredient_lookup=ingredient_lookup, groups_of=groups_of), errors


def resolve_ingredient(vocabulary: Vocabulary, name: str) -> TermId | None:
    """Resolve a name or synonym to an ingredient id (groups are not returned)."""
    return vocabulary.ingredient_lookup.get(normalize(name))
