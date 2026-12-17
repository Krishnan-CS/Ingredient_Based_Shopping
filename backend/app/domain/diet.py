"""Diet compatibility (spec: product-catalog, "Diet compatibility", "Additives of possibly animal origin",
"Diet marks on the pack").

For each diet, in this order:
1. "no" when the composition contains a group the diet rules out, an additive whose origin always rules it
   out, or the pack carries the non-vegetarian mark - whatever the label status;
2. "unknown" when the label is not complete, or when the name of a compound whose listed parts are all known names
   something the diet rules out ("Cheese Seasoning (Salt, Spices)": the cheese is not among the parts);
3. "unknown" when an additive, or a hand-written food listed without its parts, may be of animal origin for that
   diet - unless the pack's vegetarian mark vouches for it (vegetarian and eggetarian only); an additive entry
   that names a plant source is not counted;
4. "unknown" when Open Food Facts' own analysis contradicts the diet (reported as a disagreement);
5. otherwise "yes".
"""

from __future__ import annotations

import re
from collections.abc import Iterable, Mapping
from dataclasses import dataclass, field
from typing import Literal

from .normalize import normalize
from .types import TermId, Vocabulary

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


Origin = Literal["no", "maybe"]
OriginDiet = Literal["vegetarian", "vegan"]

# An additive entry that names one of these is taken to be from a plant ("E471 (from vegetable oil)").
_PLANT_SOURCE = re.compile(
    r"\b(vegetable|vegetables|plant|plants|soy|soya|soybean|sunflower|palm|palmolein|rapeseed|canola|corn|maize|"
    r"rice|cottonseed|groundnut|peanut|coconut|mustard|sesame|olive|seaweed|algae|algal|non animal)\b"
)


def origin_concerns(entries: Iterable[tuple[TermId, str, bool]], vocabulary: Vocabulary) -> dict[OriginDiet, Origin]:
    """The worst origin concern per diet among a product's recognised entries.

    `entries` are (term id, the entry's text with its sub-entries' text, whether it has sub-entries). For an
    additive, a "maybe" is dropped when the text names a plant source; a "no" never is. A hand-written food counts
    only when its parts are not listed: then they decide. A vegetarian concern is also a vegan concern."""
    worst: dict[OriginDiet, Origin] = {}
    for term_id, text, has_parts in entries:
        term = vocabulary.terms.get(term_id)
        if term is None or not term.diet_origin or (term.hand_written and has_parts):
            continue
        plant = not term.hand_written and bool(_PLANT_SOURCE.search(normalize(text)))
        for diet, value in term.diet_origin.items():
            if diet not in ("vegetarian", "vegan") or (value == "maybe" and plant):
                continue
            for d in ("vegetarian", "vegan") if diet == "vegetarian" else ("vegan",):
                if value == "no" or worst.get(d) != "no":
                    worst[d] = "no" if value == "no" else "maybe"
    return worst


@dataclass
class DietResult:
    flags: dict[Diet, DietValue]
    disagreements: list[Diet] = field(default_factory=list)
    """Diets we would have marked "yes" but OFF's analysis contradicts."""


def diet_flags(
    composition: Iterable[str],
    label_status: LabelStatus,
    off_analysis_tags: Iterable[str] = (),
    origins: Mapping[OriginDiet, Origin] | None = None,
    marks: Iterable[str] = (),
    named: Iterable[str] = (),
) -> DietResult:
    """`origins` comes from origin_concerns; `marks` are the pack's diet marks ("vegetarian",
    "non-vegetarian", "vegan"); `named` are the terms (with their groups) that known compounds' names mention."""
    present = set(composition)
    named = set(named)
    contradicted = {d for tag in off_analysis_tags for d in _OFF_CONTRADICTS.get(tag, ())}
    origins = origins or {}
    marks = set(marks)
    result = DietResult(flags={})
    for diet in DIETS:
        origin = origins.get("vegan" if diet == "vegan" else "vegetarian")
        vouched = diet in ("vegetarian", "eggetarian") and "vegetarian" in marks
        if present.intersection(DIET_RULES[diet]) or origin == "no" or "non-vegetarian" in marks:
            value: DietValue = "no"
        elif label_status != "complete" or (origin == "maybe" and not vouched) or named.intersection(DIET_RULES[diet]):
            value = "unknown"
        elif diet in contradicted:
            value = "unknown"
            result.disagreements.append(diet)
        else:
            value = "yes"
        result.flags[diet] = value
    return result
