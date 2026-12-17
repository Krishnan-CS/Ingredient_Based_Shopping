"""Resolve OFF ingredient entries to our vocabulary (design.md, decision 3).

For each entry, in order:
1. an explicit term id set by a curated override;
2. our synonyms, on the normalised label text with the processing words OFF's parser took out of it put back
   ("Curry" + en:leaf → "curry leaves"), most specific first; then on the text alone (a compound such as
   "Spices (chilli, cumin)" also by its head);
3. the entry's OFF taxonomy id, through the vocabulary's `offIds`;
4. the OFF taxonomy parents of that id, nearest first, at most `MAX_PARENT_LEVELS` up. A stop-listed parent
   (a broad concept such as "vegetable oil" or "emulsifier") ends that branch of the walk, so a specific
   ingredient is never generalised into one of them;
5. for a leaf: a stated source ("from soyabean" → soy) or a class name followed by a code ("Flavour enhancer
   627" → E627), by synonym;
6. otherwise the entry stays unrecognised, with its text - unless it is a short list OFF left whole ("627 and 631",
   "Sugar. Cocoa Solids") whose every part resolves by synonym: then it is replaced by its parts.
"""

from __future__ import annotations

import gzip
import json
import re
from collections.abc import Iterator, Mapping, Sequence
from dataclasses import dataclass, field
from pathlib import Path
from typing import Literal

from app.domain.normalize import normalize_label_text
from app.domain.types import TermId, Vocabulary
from app.ingest.off_map import ADVISORY, OffEntry

MAX_PARENT_LEVELS = 3

Via = Literal["override", "synonym", "taxonomy", "parent"]
Taxonomy = Mapping[str, Sequence[str]]
"""OFF taxonomy id → its parent ids."""

_HEAD = re.compile(r"[(\[{:]")

# OFF processing tags that follow the ingredient's name on a label ("curry leaves", "milk solids"); every other
# tag comes before it ("hydrogenated", "dried"), its hyphens read as spaces.
_SUFFIXES: Mapping[str, tuple[str, ...]] = {
    "en:leaf": ("leaves", "leaf"),
    "en:powder": ("powder",),
    "en:solids": ("solids",),
    "en:flakes": ("flakes",),
    "en:flour": ("flour",),
    "en:extract": ("extract",),
    "en:seed": ("seeds", "seed"),
    "en:pulp": ("pulp",),
    "en:juice": ("juice",),
    "en:syrup": ("syrup",),
    "en:paste": ("paste",),
    "en:grits": ("grits",),
    "en:pieces": ("pieces",),
    "en:pureed": ("puree",),
}


def _word(tag: str) -> str:
    return tag.split(":", 1)[-1].replace("-", " ")


def processed_texts(text: str, processing: str | None) -> list[str]:
    """The label text with OFF's processing words put back, most specific first: every tag, then each one alone.
    "Curry" + "en:leaf,en:dried" → "dried curry leaves", "dried curry leaf", "curry leaves", "curry leaf",
    "dried curry"."""
    tags = [t.strip() for t in (processing or "").split(",") if t.strip()]
    if not tags:
        return []

    def build(chosen: list[str]) -> list[str]:
        before = " ".join(_word(t) for t in chosen if t not in _SUFFIXES)
        variants = [""]
        for t in chosen:
            if t in _SUFFIXES:
                variants = [f"{v} {s}" for v in variants for s in _SUFFIXES[t]]
        return [" ".join(p for p in (before, text, v.strip()) if p) for v in variants]

    out: list[str] = []
    for chosen in [tags, *([t] for t in tags)] if len(tags) > 1 else [tags]:
        out.extend(c for c in build(chosen) if c not in out)
    return out


@dataclass
class ResolvedEntry:
    text: str
    id: TermId | None
    """None when unrecognised."""
    via: Via | None = None
    off_id: str | None = None
    contains: list[ResolvedEntry] = field(default_factory=list)


def load_taxonomy(path: Path) -> dict[str, list[str]]:
    """Parents of every taxonomy id, from OFF's ingredients.json (optionally gzipped)."""
    raw = path.read_bytes()
    if raw[:2] == b"\x1f\x8b":
        raw = gzip.decompress(raw)
    return {tid: list(node.get("parents") or ()) for tid, node in json.loads(raw).items()}


def _by_text(text: str, has_parts: bool, vocabulary: Vocabulary) -> TermId | None:
    term = vocabulary.ingredient_lookup.get(normalize_label_text(text))
    if term is None and has_parts:
        term = vocabulary.ingredient_lookup.get(normalize_label_text(_HEAD.split(text, maxsplit=1)[0]))
    return term


def _by_parents(off_id: str, vocabulary: Vocabulary, taxonomy: Taxonomy) -> TermId | None:
    frontier = list(taxonomy.get(off_id, ()))
    seen = {off_id}
    for _ in range(MAX_PARENT_LEVELS):
        upward: list[str] = []
        for parent in frontier:
            if parent in seen or parent in vocabulary.off_stop_list:
                continue
            seen.add(parent)
            if parent in vocabulary.off_lookup:
                return vocabulary.off_lookup[parent]
            upward.extend(taxonomy.get(parent, ()))
        frontier = upward
    return None


_FROM = re.compile(r"^from\s+(.+)$")
# A class name followed by an additive code: "Acidity Regulator-330", "Flavour enhancer 627", "Colour (E150d)".
_CLASS_AND_CODE = re.compile(
    r"^(?P<head>.*?[a-z].*?)[\s:(\-]+(?P<code>(?:e|ins)?\s*\d{3,4}\s*[a-z]?(?:\s*\(?[ivx]+\)?)?)\)?$", re.IGNORECASE
)


def _by_qualified_text(text: str, vocabulary: Vocabulary) -> TermId | None:
    """A leaf named by what it is from ("from soyabean") or by its class and code ("Flavour enhancer 627")."""
    lookup = vocabulary.ingredient_lookup
    if (m := _FROM.match(normalize_label_text(text))) is not None:
        return lookup.get(m.group(1))
    if (m := _CLASS_AND_CODE.match(text.strip())) is not None and _is_additive_class(
        lookup.get(normalize_label_text(m.group("head"))), vocabulary
    ):
        return lookup.get(normalize_label_text(m.group("code")))
    return None


_ADDITIVE_CODE = re.compile(r"^e\d")


def _is_additive_class(term: TermId | None, vocabulary: Vocabulary) -> bool:
    """A class name such as "acidity-regulator" or "colour": in the additives group, not an additive itself.
    "Sugar 500" is a lost comma, not a class and a code."""
    return term is not None and not _ADDITIVE_CODE.match(term) and "additives" in vocabulary.groups_of.get(term, [])


# Where a list OFF left whole may be split: ",", ";", ". ", " & ", " and ".
_LIST_SEPARATOR = re.compile(r"\s*(?:[,;]|\.\s+|\s&\s|\sand\s)\s*", re.IGNORECASE)
_OPEN, _CLOSE = "([{", ")]}"


def _known_parts(text: str, vocabulary: Vocabulary) -> list[tuple[str, TermId]] | None:
    """The parts of an unrecognised leaf such as "627 and 631" or "Milk and Active Lactic Culture", when it is a list
    whose every part resolves by synonym; otherwise None. Never splits advisory text ("may contain …")."""
    if ADVISORY.search(normalize_label_text(text)):
        return None
    parts: list[str] = []
    start = 0
    for m in _LIST_SEPARATOR.finditer(text):
        before = text[: m.start()]
        depth = sum(before.count(c) for c in _OPEN) - sum(before.count(c) for c in _CLOSE)
        if depth == 0:
            parts.append(text[start : m.start()])
            start = m.end()
    parts.append(text[start:])
    parts = [p.strip(" .") for p in parts if p.strip(" .")]
    if len(parts) < 2:
        return None
    terms = [vocabulary.ingredient_lookup.get(normalize_label_text(p)) for p in parts]
    if any(t is None for t in terms):
        return None
    return [(p, t) for p, t in zip(parts, terms, strict=True) if t is not None]


def _resolve_list(entries: Sequence[OffEntry], vocabulary: Vocabulary, taxonomy: Taxonomy) -> list[ResolvedEntry]:
    out: list[ResolvedEntry] = []
    for e in entries:
        r = resolve_entry(e, vocabulary, taxonomy)
        parts = _known_parts(r.text, vocabulary) if r.id is None and not r.contains else None
        if parts is None:
            out.append(r)
        else:
            out.extend(ResolvedEntry(text=p, id=t, via="synonym") for p, t in parts)
    return out


def resolve_entry(entry: OffEntry, vocabulary: Vocabulary, taxonomy: Taxonomy) -> ResolvedEntry:
    contains = _resolve_list(entry.contains, vocabulary, taxonomy)
    term: TermId | None = None
    via: Via | None = None
    if entry.explicit_id is not None:
        found = vocabulary.terms.get(entry.explicit_id)
        if found is not None and found.kind == "ingredient":
            term, via = found.id, "override"
    if term is None:
        for candidate in processed_texts(entry.text, entry.processing):
            if (term := vocabulary.ingredient_lookup.get(normalize_label_text(candidate))) is not None:
                via = "synonym"
                break
    if term is None and (term := _by_text(entry.text, bool(entry.contains), vocabulary)) is not None:
        via = "synonym"
    if term is None and entry.off_id:
        if (term := vocabulary.off_lookup.get(entry.off_id)) is not None:
            via = "taxonomy"
        elif (term := _by_parents(entry.off_id, vocabulary, taxonomy)) is not None:
            via = "parent"
    if term is None and not entry.contains and (term := _by_qualified_text(entry.text, vocabulary)) is not None:
        via = "synonym"
    return ResolvedEntry(text=entry.text, id=term, via=via, off_id=entry.off_id, contains=contains)


def resolve_entries(entries: Sequence[OffEntry], vocabulary: Vocabulary, taxonomy: Taxonomy) -> list[ResolvedEntry]:
    return _resolve_list(entries, vocabulary, taxonomy)


def walk(entries: Sequence[ResolvedEntry]) -> Iterator[ResolvedEntry]:
    """Every entry, sub-entries included (depth first, label order)."""
    for e in entries:
        yield e
        yield from walk(e.contains)
