"""Shop-by shelves (spec: shelves). Rules live in src/data/curation/shelves.json."""

from __future__ import annotations

import json
import re
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from app.settings import REPO_ROOT

SHELVES_FILE = REPO_ROOT / "src" / "data" / "curation" / "shelves.json"


@dataclass(frozen=True)
class Shelf:
    id: str
    label: str
    off_tags: frozenset[str]
    name_match: re.Pattern[str] | None
    exclude_name_match: re.Pattern[str] | None


def _words(pattern: str | None) -> re.Pattern[str] | None:
    return re.compile(rf"\b(?:{pattern})\b", re.IGNORECASE) if pattern else None


def parse_shelves(data: Mapping[str, Any]) -> list[Shelf]:
    shelves: list[Shelf] = []
    seen: set[str] = set()
    for s in data["shelves"]:
        if s["id"] in seen:
            raise ValueError(f'Shelf id "{s["id"]}" is used more than once')
        seen.add(s["id"])
        shelves.append(
            Shelf(
                id=s["id"],
                label=s["label"],
                off_tags=frozenset(s.get("offTags") or ()),
                name_match=_words(s.get("nameMatch")),
                exclude_name_match=_words(s.get("excludeNameMatch")),
            )
        )
    return shelves


def load_shelves(path: Path = SHELVES_FILE) -> list[Shelf]:
    return parse_shelves(json.loads(path.read_text()))


def assign_shelves(name: str, off_categories: Iterable[str], shelves: Sequence[Shelf]) -> list[str]:
    """Shelf ids a product is on, in shelf order: a tag or name match, unless the name is excluded."""
    tags = set(off_categories)
    out: list[str] = []
    for shelf in shelves:
        if shelf.exclude_name_match and shelf.exclude_name_match.search(name):
            continue
        if tags & shelf.off_tags or (shelf.name_match and shelf.name_match.search(name)):
            out.append(shelf.id)
    return out
