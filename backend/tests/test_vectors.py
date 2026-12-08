"""Shared test vectors: the same cases run in Vitest (src/domain/vectors.test.ts)."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest

from app.domain.catalog import validate_catalog
from app.domain.diet import diet_flags
from app.domain.match import composition_of, matches
from app.domain.normalize import normalize, normalize_label_text
from app.domain.types import IngredientEntry
from app.domain.vocabulary import build_vocabulary, resolve_ingredient
from app.settings import REPO_ROOT

VECTORS = Path(__file__).resolve().parents[2] / "shared" / "test-vectors"


def load(name: str) -> Any:
    return json.loads((VECTORS / name).read_text(encoding="utf-8"))


FIXTURE = load("fixture-catalog.json")
VOCABULARY, VOCAB_ERRORS = build_vocabulary(FIXTURE["vocabulary"])
VALIDATED = validate_catalog(FIXTURE)
NORMALIZE = load("normalize.json")


@pytest.mark.parametrize(("text", "expected"), NORMALIZE["normalize"])
def test_normalize(text: str, expected: str) -> None:
    assert normalize(text) == expected


@pytest.mark.parametrize(("text", "expected"), NORMALIZE["normalizeLabelText"])
def test_normalize_label_text(text: str, expected: str) -> None:
    assert normalize_label_text(text) == expected


@pytest.mark.parametrize("case", load("resolution.json"), ids=lambda c: c["name"])
def test_resolution(case: dict[str, Any]) -> None:
    assert resolve_ingredient(VOCABULARY, case["name"]) == case["expected"]


def test_fixture_catalog_is_valid() -> None:
    assert VOCAB_ERRORS == []
    assert VALIDATED.errors == []


@pytest.mark.parametrize(("product_id", "expected"), load("composition.json").items())
def test_composition(product_id: str, expected: list[str]) -> None:
    product = next(p for p in VALIDATED.products if p.id == product_id)
    assert sorted(composition_of(product.ingredients, VOCABULARY)) == expected


@pytest.mark.parametrize("case", load("filters.json"), ids=lambda c: c["name"])
def test_filters(case: dict[str, Any]) -> None:
    result = [
        p.id
        for p in VALIDATED.products
        if matches(composition_of(p.ingredients, VOCABULARY), case["include"], case["exclude"])
    ]
    assert result == case["expected"]


VALIDATION = load("validation.json")


@pytest.mark.parametrize("case", VALIDATION["products"], ids=lambda c: c["name"])
def test_product_validation(case: dict[str, Any]) -> None:
    result = validate_catalog({"vocabulary": FIXTURE["vocabulary"], "products": case["products"]})
    assert [p.id for p in result.products] == case["valid"]
    assert len(result.errors) == len(case["errors"])
    for got, want in zip(result.errors, case["errors"], strict=True):
        assert got.product_id == want["productId"]
        assert want["contains"] in got.message


@pytest.mark.parametrize("case", VALIDATION["vocabulary"], ids=lambda c: c["name"])
def test_vocabulary_validation(case: dict[str, Any]) -> None:
    _, errors = build_vocabulary(case["vocabulary"])
    messages = [e.message for e in errors]
    for fragment in case["errors"]:
        assert any(fragment in m for m in messages), (fragment, messages)


@pytest.mark.parametrize("case", VALIDATION["validVocabulary"], ids=lambda c: c["name"])
def test_valid_vocabulary(case: dict[str, Any]) -> None:
    vocabulary, errors = build_vocabulary(case["vocabulary"])
    assert errors == []
    for term in case["vocabulary"]["ingredients"]:
        for off_id in term.get("offIds", []):
            assert vocabulary.off_lookup[off_id] == term["id"]


DIETS = load("diets.json")
REAL_VOCABULARY, _ = build_vocabulary(json.loads((REPO_ROOT / "src" / "data" / "vocabulary.json").read_text()))


@pytest.mark.parametrize("case", DIETS, ids=lambda c: c["name"])
def test_diet_flags(case: dict[str, Any]) -> None:
    entries = []
    for text in case["ingredients"]:
        term = resolve_ingredient(REAL_VOCABULARY, text)
        assert term is not None, f"{text!r} does not resolve in src/data/vocabulary.json"
        entries.append(IngredientEntry(text=text, id=term))
    result = diet_flags(composition_of(entries, REAL_VOCABULARY), case["status"], case.get("off", []))
    assert result.flags == case["expected"]
    assert result.disagreements == case.get("disagreements", [])


LABEL_FILTERS = load("label-filters.json")


@pytest.mark.parametrize("case", LABEL_FILTERS["cases"], ids=lambda c: c["name"])
def test_label_filters(case: dict[str, Any]) -> None:
    from app.domain.match import passes_filters

    got = [
        p["id"]
        for p in LABEL_FILTERS["products"]
        if passes_filters(
            p["composition"], p["textHits"], p["labelStatus"], case["include"], case["exclude"], case["completeOnly"]
        )
    ]
    assert got == case["expected"]
