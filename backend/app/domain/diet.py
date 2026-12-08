"""Diet compatibility (spec: product-catalog, "Diet compatibility").

A product is "no" for a diet when its composition contains a group the diet rules out, whatever its label
status; "yes" only when its label is complete and nothing rules the diet out; otherwise "unknown".
Open Food Facts' own analysis can only make us more cautious: if it calls a product non-vegetarian or
non-vegan where we would say "yes", the answer becomes "unknown" and the disagreement is reported.
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping
from dataclasses import dataclass, field
from typing import Literal

Diet = Literal["vegetarian", "eggetarian", "vegan", "jain"]
DietValue = Literal["yes", "no", "unknown"]
LabelStatus = Literal["complete", "partial", "missing"]

DIETS: tuple[Diet, ...] = ("vegetarian", "eggetarian", "vegan", "jain")

_VEGETARIAN = ("meat-and-poultry", "fish-and-seafood", "eggs", "gelatin-and-collagen")
_NON_EGG = tuple(g for g in _VEGETARIAN if g != "eggs")

DIET_RULES: Mapping[Diet, tuple[str, ...]] = {
    "vegetarian": _VEGETARIAN,
    "eggetarian": _NON_EGG,
    "vegan": (*_VEGETARIAN, "milk-and-dairy", "bee-products"),
    "jain": (*_VEGETARIAN, "root-vegetables", "bee-products"),
}
"""The vocabulary groups each diet rules out."""

# OFF's "vegetarian" allows eggs and dairy, so "non-vegetarian" means meat, fish or gelatin: it contradicts
# every one of our diets. "non-vegan" contradicts only vegan.
_OFF_CONTRADICTS: Mapping[str, tuple[Diet, ...]] = {
    "en:non-vegetarian": DIETS,
    "en:non-vegan": ("vegan",),
}


@dataclass
class DietResult:
    flags: dict[Diet, DietValue]
    disagreements: list[Diet] = field(default_factory=list)
    """Diets we would have marked "yes" but OFF's analysis contradicts."""


def diet_flags(
    composition: Iterable[str], label_status: LabelStatus, off_analysis_tags: Iterable[str] = ()
) -> DietResult:
    present = set(composition)
    contradicted = {d for tag in off_analysis_tags for d in _OFF_CONTRADICTS.get(tag, ())}
    result = DietResult(flags={})
    for diet in DIETS:
        if present.intersection(DIET_RULES[diet]):
            value: DietValue = "no"
        elif label_status != "complete":
            value = "unknown"
        elif diet in contradicted:
            value = "unknown"
            result.disagreements.append(diet)
        else:
            value = "yes"
        result.flags[diet] = value
    return result
