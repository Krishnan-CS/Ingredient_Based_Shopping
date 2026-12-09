"""Names → term ids (design, "The model returns names and enums; the server resolves them").

Names are looked up in the vocabulary's normalised names and synonyms (catalog.term_synonym, the same lookup
ingestion uses), with a plural/singular fallback. An avoided name that is a quick exclusion ("palm oil",
"preservatives") means that exclusion's group. A name that matches nothing is reported as not understood and
never replaced by a guess. A term in both include and avoid is avoided: exclusion wins.
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping
from dataclasses import dataclass, field

from sqlalchemy import Connection, select

from app.ask.schema import Interpretation, exclusion_terms, quick_exclusions
from app.db import tables as t
from app.domain.normalize import normalize


@dataclass
class Resolved:
    shelf: str | None = None
    include: list[str] = field(default_factory=list)
    avoid: list[str] = field(default_factory=list)
    prefer: list[str] = field(default_factory=list)
    limit: list[str] = field(default_factory=list)
    nutrients: dict[str, float] = field(default_factory=dict)
    diet: str | None = None
    fewer_additives: bool = False
    not_understood: list[str] = field(default_factory=list)


def name_lookup(conn: Connection) -> dict[str, str]:
    """Normalised name or synonym → term id."""
    rows = conn.execute(select(t.term_synonym.c.normalized, t.term_synonym.c.term_id))
    return {normalized: term_id for normalized, term_id in rows}


def _candidates(key: str) -> list[str]:
    out = [key]
    if key.endswith("es"):
        out.append(key[:-2])
    if key.endswith("s"):
        out.append(key[:-1])
    else:
        out.append(key + "s")
    return out


def lookup_name(lookup: Mapping[str, str], name: str) -> str | None:
    key = normalize(name)
    if not key:
        return None
    return next((lookup[k] for k in _candidates(key) if k in lookup), None)


def exclusion_names() -> dict[str, str]:
    """A quick exclusion's label or id (normalised) → its group, e.g. "palm oil" → palm-oil-group. An avoided
    name that is a quick exclusion means the whole group, as the browse page's switch does."""
    out: dict[str, str] = {}
    for x in quick_exclusions()["exclusions"]:
        for name in (x["label"], x["id"]):
            out[normalize(name)] = x["termId"]
    return out


def _unique(ids: Iterable[str]) -> list[str]:
    return list(dict.fromkeys(ids))


def resolve(interpretation: Interpretation, lookup: Mapping[str, str]) -> Resolved:
    not_understood = list(interpretation.not_understood)

    def ids(names: list[str], groups: Mapping[str, str] | None = None) -> list[str]:
        out: list[str] = []
        for name in names:
            term_id = lookup_name(groups, name) if groups else None
            term_id = term_id or lookup_name(lookup, name)
            if term_id is None:
                if name.strip() and name not in not_understood:
                    not_understood.append(name.strip())
            else:
                out.append(term_id)
        return _unique(out)

    terms = exclusion_terms()
    avoid = _unique([*ids(interpretation.avoid, exclusion_names()), *(terms[x] for x in interpretation.exclusions)])
    limit = [x for x in ids(interpretation.limit) if x not in avoid]
    return Resolved(
        shelf=interpretation.shelf,
        include=[x for x in ids(interpretation.include) if x not in avoid],
        avoid=avoid,
        prefer=[x for x in ids(interpretation.prefer) if x not in avoid and x not in limit],
        limit=limit,
        nutrients=interpretation.nutrients.as_dict(),
        diet=interpretation.diet,
        fewer_additives=interpretation.fewer_additives,
        not_understood=not_understood,
    )
