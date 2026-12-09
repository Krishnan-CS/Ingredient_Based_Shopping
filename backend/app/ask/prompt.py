"""The system prompt (design, "Prompt: short system prompt with the closed lists and worked examples").

Built from the curation files, so it follows the shelves and quick exclusions. The ingredient vocabulary is never
sent: the model writes names as the user did and the server resolves them.
"""

from __future__ import annotations

import json
from functools import cache
from typing import Any

from app.ask.schema import Interpretation, quick_exclusions
from app.domain.shelves import load_shelves

# Mirrors NUTRIENT_PRESETS in src/ui/nutrients.ts (a test keeps them equal); added sugars has no preset there.
NUTRIENT_PRESETS: dict[str, float] = {
    "protein_min": 10,
    "fibre_min": 6,
    "sugar_max": 5,
    "sodium_max": 120,
    "satfat_max": 1.5,
}
ADDED_SUGAR_LOW = 5.0

NUTRIENT_HELP = {
    "protein_min": ("g", "high protein", NUTRIENT_PRESETS["protein_min"]),
    "fibre_min": ("g", "high fibre", NUTRIENT_PRESETS["fibre_min"]),
    "sugar_max": ("g", "low sugar", NUTRIENT_PRESETS["sugar_max"]),
    "added_sugar_max": ("g", "low added sugar", ADDED_SUGAR_LOW),
    "sodium_max": ("mg", "low salt / low sodium", NUTRIENT_PRESETS["sodium_max"]),
    "satfat_max": ("g", "low saturated fat", NUTRIENT_PRESETS["satfat_max"]),
}

EXAMPLES: list[tuple[str, dict[str, Any]]] = [
    (
        "muesli with low added sugars, high protein and clean ingredients",
        {
            "shelf": "muesli-granola",
            "nutrients": {"added_sugar_max": 5, "protein_min": 10},
            "fewer_additives": True,
        },
    ),
    ("maida free biscuits", {"shelf": "biscuits-cookies", "avoid": ["maida"]}),
    (
        "namkeen bina palm oil ke, aur namak kam ho",
        {"shelf": "namkeen", "exclusions": ["palm-oil"], "nutrients": {"sodium_max": 120}},
    ),
    (
        "oats made with almonds, less jaggery, sat fat under 1 g, vegan",
        {
            "shelf": "oats",
            "include": ["almonds"],
            "limit": ["jaggery"],
            "nutrients": {"satfat_max": 1},
            "diet": "vegan",
        },
    ),
    (
        "jain snacks with more millets and no artificial colours",
        {"diet": "jain", "prefer": ["millets"], "exclusions": ["artificial-colours"]},
    ),
    (
        "cheap tasty chocolate without xanthophyllum",
        {"shelf": "chocolates", "avoid": ["xanthophyllum"], "not_understood": ["cheap", "tasty"]},
    ),
]


def _full(answer: dict[str, Any]) -> str:
    """An example answer with every field, so empty fields read as the normal case."""
    full = Interpretation.model_validate(answer).model_dump()
    full["nutrients"] = {k: v for k, v in full["nutrients"].items() if v is not None}
    return json.dumps(full, ensure_ascii=False, separators=(",", ":"))


@cache
def system_prompt() -> str:
    shelves = "\n".join(f"- {s.id}: {s.label}" for s in load_shelves())
    qx = quick_exclusions()
    exclusions = "\n".join(f"- {x['id']}: {x['label']}" for x in qx["exclusions"])
    fewer = qx["presets"]["fewer-additives"]["description"]
    nutrients = "\n".join(
        f"- {key} ({unit} per 100 g): {words} -> {value:g}" for key, (unit, words, value) in NUTRIENT_HELP.items()
    )
    examples = "\n".join(f"Request: {request}\nJSON: {_full(answer)}" for request, answer in EXAMPLES)
    return f"""You turn a shopper's request for packaged food in India into search filters, as JSON.
Requests may be in English, Hindi words or Hinglish ("bina" = without, "kam" = less or low, "zyada" = more or
high, "cheeni" = sugar, "namak" = salt). Fill only what the request asks for; leave every other field empty or
null. Never copy values from the examples: each request stands alone.

Fields:
- shelf: one shelf id from the list, only when the request names that kind of product; null for general words
  such as "snacks" or "food".
- include: ingredients every product must contain ("with X", "made with X").
- avoid: ingredients to keep out ("no X", "without X", "X free", "bina X").
- prefer: ingredients to have more of ("more X", "rich in X", "prefer X").
- limit: ingredients to have less of ("less X", "low X", "kam X") when X is an ingredient, not a nutrient.
- exclusions: ids from the quick exclusion list, only for the ones the request names, used instead of avoid.
  "No added sugar" or "without added sugar" is the added-sugars exclusion, not a nutrient.
- nutrients: thresholds per 100 g. Use the user's number when given, else the default below.
- diet: vegetarian, eggetarian, vegan or jain, only when stated.
- fewer_additives: true only for general words such as "clean", "no junk", "no chemicals" or "fewer additives".
  {fewer} When the request names one kind (e.g. "no artificial colours"), use exclusions instead.
- not_understood: words or phrases about price, taste, brand, pack size or anything else no field can express.

Protein, fibre, sugar, salt, sodium and saturated fat are nutrients: put them in nutrients, never in an
ingredient list (except "added sugars", a quick exclusion). Write ingredient names as the user wrote them, one
ingredient per entry, in singular or plural as written. Never guess an ingredient the user did not name. Never
put the same ingredient in two lists.

Shelves:
{shelves}

Quick exclusions:
{exclusions}

Nutrients (default for vague words):
{nutrients}

Examples:
{examples}"""
