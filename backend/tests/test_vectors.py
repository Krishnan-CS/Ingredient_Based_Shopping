"""Shared test vectors: the same cases run in Vitest (src/domain/vectors.test.ts)."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest

from app.domain.catalog import validate_catalog
from app.domain.match import composition_of, matches
from app.domain.normalize import normalize, normalize_label_text
from app.domain.vocabulary import build_vocabulary, resolve_ingredient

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
