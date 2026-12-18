"""Vocabulary building and ingredient lookup. Mirrors src/domain/vocabulary.ts."""

from __future__ import annotations

import re
from collections.abc import Iterable, Mapping
from typing import Any

from .normalize import normalize
from .types import CatalogError, Term, TermId, Vocabulary

_SLUG = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
_OFF_ID = re.compile(r"^[a-z]{2,3}:\S+$")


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
        add(
            Term(
                id=i["id"],
                name=i["name"],
                kind="ingredient",
                synonyms=tuple(i.get("synonyms") or ()),
                off_ids=tuple(i.get("offIds") or ()),
                off_allergen_ids=tuple(i.get("offAllergenIds") or ()),
                diet_origin=dict(i.get("dietOrigin") or {}),
                hand_written=bool(i.get("handWritten")),
                counts_as=tuple(i.get("countsAs") or ()),
            )
        )
    for g in data.get("groups", []):
        add(
            Term(
                id=g["id"],
                name=g["name"],
                kind="group",
                synonyms=tuple(g.get("synonyms") or ()),
                members=tuple(g["members"]),
                rationale=g.get("rationale"),
                off_allergen_ids=tuple(g.get("offAllergenIds") or ()),
            )
        )
        if g.get("offIds"):
            errors.append(CatalogError(f'Group "{g["id"]}" lists taxonomy ids; only ingredients may'))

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

    # "Hydrogenated palm oil" counts as palm oil too, with palm oil's groups: one label entry, both terms.
    for term in terms.values():
        for other in term.counts_as:
            target = terms.get(other)
            if target is None or target.kind != "ingredient":
                errors.append(CatalogError(f'"{term.id}" counts as "{other}", which is not a known ingredient'))
                continue
            own = groups_of.setdefault(term.id, [])
            own.extend(t for t in (other, *groups_of.get(other, ())) if t not in own)

    # Every OFF taxonomy id and allergen tag must point to exactly one term.
    off_lookup: dict[str, TermId] = {}
    off_allergen_lookup: dict[str, TermId] = {}
    for term in terms.values():
        for lookup, ids, label in (
            (off_lookup, term.off_ids, "Taxonomy id"),
            (off_allergen_lookup, term.off_allergen_ids, "Allergen tag"),
        ):
            for off_id in ids:
                if not _OFF_ID.match(off_id):
                    errors.append(CatalogError(f'{label} "{off_id}" on "{term.id}" is not of the form "en:name"'))
                    continue
                existing = lookup.get(off_id)
                if existing is not None and existing != term.id:
                    errors.append(CatalogError(f'{label} "{off_id}" maps to both "{existing}" and "{term.id}"'))
                    continue
                lookup[off_id] = term.id

    # The stop list only limits the parent walk; a stop-listed id may still be mapped directly.
    stop_list = frozenset(data.get("offStopList") or ())

    vocabulary = Vocabulary(
        terms=terms,
        ingredient_lookup=ingredient_lookup,
        groups_of=groups_of,
        off_lookup=off_lookup,
        off_allergen_lookup=off_allergen_lookup,
        off_stop_list=stop_list,
    )
    return vocabulary, errors


def resolve_ingredient(vocabulary: Vocabulary, name: str) -> TermId | None:
    """Resolve a name or synonym to an ingredient id (groups are not returned)."""
    return vocabulary.ingredient_lookup.get(normalize(name))


def name_table(terms: Iterable[Term]) -> dict[str, TermId]:
    """Normalised name or synonym → term id, ingredients and groups alike; the first term to claim a name keeps it.
    Stored as catalog.term_synonym; the Ask page resolves names with it."""
    table: dict[str, TermId] = {}
    for term in terms:
        for name in (term.name, *term.synonyms):
            key = normalize(name)
            if key:
                table.setdefault(key, term.id)
    return table
