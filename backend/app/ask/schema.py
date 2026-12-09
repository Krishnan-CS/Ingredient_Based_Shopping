"""What the model may answer (ask, "Request interpreted into filters").

Everything with a closed set is an enum built from the curation files: shelves, quick exclusions, diets. Nutrient
thresholds are an object with one optional property per bound. Only ingredient names are free text; the server
resolves them through the vocabulary (app.ask.resolve). The JSON schema of `Interpretation` is sent to Ollama as
`format`, so decoding is constrained to it.
"""

from __future__ import annotations

import json
from enum import StrEnum
from functools import cache
from typing import Any

from pydantic import BaseModel, ConfigDict, Field

from app.domain.match import NUTRIENT_BOUNDS
from app.domain.shelves import load_shelves
from app.settings import REPO_ROOT

QUICK_EXCLUSIONS_FILE = REPO_ROOT / "src" / "data" / "curation" / "quick-exclusions.json"
DIETS = ("vegetarian", "eggetarian", "vegan", "jain")
MAX_NAMES = 12


@cache
def quick_exclusions() -> dict[str, Any]:
    """The browse page's quick exclusions and the "Fewer additives" preset."""
    return json.loads(QUICK_EXCLUSIONS_FILE.read_text())


def exclusion_terms() -> dict[str, str]:
    """Quick exclusion id → the vocabulary term it excludes."""
    return {x["id"]: x["termId"] for x in quick_exclusions()["exclusions"]}


def fewer_additives_terms() -> list[str]:
    return list(quick_exclusions()["presets"]["fewer-additives"]["termIds"])


ShelfId = StrEnum("ShelfId", {s.id: s.id for s in load_shelves()})  # type: ignore[misc]
ExclusionId = StrEnum("ExclusionId", {x: x for x in exclusion_terms()})  # type: ignore[misc]
DietId = StrEnum("DietId", {d: d for d in DIETS})  # type: ignore[misc]


class _Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", use_enum_values=True)


class NutrientBounds(_Strict):
    """Per 100 g (or 100 ml for drinks). Sodium in mg, the rest in g. Leave a bound null unless asked for."""

    protein_min: float | None = Field(default=None, ge=0)
    fibre_min: float | None = Field(default=None, ge=0)
    sugar_max: float | None = Field(default=None, ge=0)
    added_sugar_max: float | None = Field(default=None, ge=0)
    sodium_max: float | None = Field(default=None, ge=0)
    satfat_max: float | None = Field(default=None, ge=0)

    def as_dict(self) -> dict[str, float]:
        return {k: v for k, v in self.model_dump().items() if v is not None}


assert set(NutrientBounds.model_fields) == set(NUTRIENT_BOUNDS), "NutrientBounds must match NUTRIENT_BOUNDS"


def _names() -> Any:
    return Field(default_factory=list, max_length=MAX_NAMES)


class Interpretation(_Strict):
    """The model's reading of a request. Ingredient lists hold names as the user wrote them (e.g. "maida")."""

    shelf: ShelfId | None = None  # type: ignore[valid-type]
    include: list[str] = _names()
    """Ingredients every product must contain."""
    avoid: list[str] = _names()
    """Ingredients no product may contain."""
    prefer: list[str] = _names()
    """Ingredients to rank higher."""
    limit: list[str] = _names()
    """Ingredients to rank lower."""
    exclusions: list[ExclusionId] = Field(default_factory=list)  # type: ignore[valid-type]
    nutrients: NutrientBounds = Field(default_factory=NutrientBounds)
    diet: DietId | None = None  # type: ignore[valid-type]
    fewer_additives: bool = False
    not_understood: list[str] = _names()
    """Parts of the request that none of the fields can express."""


def _inline(node: Any, defs: dict[str, Any]) -> Any:
    if isinstance(node, dict):
        if "$ref" in node:
            return _inline(defs[node["$ref"].rsplit("/", 1)[-1]], defs)
        return {k: _inline(v, defs) for k, v in node.items() if k not in ("$defs", "title", "description")}
    if isinstance(node, list):
        return [_inline(x, defs) for x in node]
    return node


@cache
def output_format() -> dict[str, Any]:
    """The JSON schema sent as Ollama's `format`, with references inlined and descriptions dropped."""
    schema = Interpretation.model_json_schema()
    return _inline(schema, schema.get("$defs", {}))
