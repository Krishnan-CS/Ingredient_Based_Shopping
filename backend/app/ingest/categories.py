"""Map Open Food Facts category tags to the app's categories (catalog-ingestion, "Category mapping")."""

from __future__ import annotations

import json
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path

from app.settings import REPO_ROOT

OTHER = "Other"
CATEGORY_MAP_PATH = REPO_ROOT / "src" / "data" / "curation" / "off-category-map.json"


@dataclass(frozen=True)
class CategoryRule:
    category: str
    priority: int


def load_category_map(path: Path = CATEGORY_MAP_PATH) -> dict[str, CategoryRule]:
    raw = json.loads(path.read_text())["categories"]
    return {tag: CategoryRule(rule["category"], int(rule["priority"])) for tag, rule in raw.items()}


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
