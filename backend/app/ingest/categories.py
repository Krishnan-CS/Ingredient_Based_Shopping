"""Map Open Food Facts category tags to the app's categories (catalog-ingestion, "Category mapping")."""

from __future__ import annotations

import json
import re
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path

from app.domain.normalize import normalize
from app.settings import REPO_ROOT

OTHER = "Other"
NON_FOOD = "Non-food"
"""Cosmetics, household goods, tobacco and pet food: kept out of browsing and of the coverage figures."""
CATEGORY_MAP_PATH = REPO_ROOT / "src" / "data" / "curation" / "off-category-map.json"


@dataclass(frozen=True)
class CategoryRule:
    category: str
    priority: int


def load_category_map(path: Path = CATEGORY_MAP_PATH) -> dict[str, CategoryRule]:
    raw = json.loads(path.read_text())["categories"]
    return {tag: CategoryRule(rule["category"], int(rule["priority"])) for tag, rule in raw.items()}


# Cosmetic (INCI) ingredient names. One of these marks a cosmetic or toothpaste on its own; the others ("aqua",
# "parfum"...) only in pairs, since a sauce may list "aqua" for water. Names that foods also carry are left out:
# parabens (food preservatives in India), sodium fluoride (fluoridated salt), dimethicone (E900, in frying oils)
# and disodium EDTA (E385, in sauces).
_INCI_STRONG = re.compile(
    r"\b(?:phenoxyethanol|sodium laur(?:yl|eth) sul(?:f|ph)ate|cocamidopropyl betaine"
    r"|sodium monofluorophosphate|paraffinum liquidum)\b"
)
_INCI_WEAK = re.compile(
    r"\b(?:aqua|parfum|cetearyl alcohol|carbomer|glyceryl stearate|cetyl alcohol"
    r"|triethanolamine)\b"
)


def looks_like_cosmetic(texts: Iterable[str]) -> bool:
    """The ingredient list is a cosmetic's: "Aqua, Sodium Laureth Sulfate, Cocamidopropyl Betaine, Parfum"."""
    t = normalize(" ".join(texts))
    return _INCI_STRONG.search(t) is not None or len(set(_INCI_WEAK.findall(t))) >= 2


def map_category(tags: Sequence[str], rules: Mapping[str, CategoryRule]) -> str:
    """The highest-priority mapped tag wins; on a tie, the tag OFF lists later (more specific) wins."""
    best: tuple[int, int] | None = None
    category = OTHER
    for position, tag in enumerate(tags):
        rule = rules.get(tag)
        if rule is None:
            continue
        rank = (rule.priority, position)
        if best is None or rank > best:
            best, category = rank, rule.category
    return category
