"""Shelf assignment (spec: shelves), from shared/test-vectors/shelves.json."""

from __future__ import annotations

from typing import Any

import pytest

from app.domain.shelves import assign_shelves, load_shelves, parse_shelves

from .test_vectors import load

SHELVES = load_shelves()


@pytest.mark.parametrize("case", load("shelves.json")["cases"], ids=lambda c: c["name"])
def test_assign_shelves(case: dict[str, Any]) -> None:
    assert assign_shelves(case["productName"], case["offCategories"], SHELVES) == case["expected"]


def test_shelf_ids_are_unique() -> None:
    with pytest.raises(ValueError, match="more than once"):
        parse_shelves({"shelves": [{"id": "a", "label": "A"}, {"id": "a", "label": "B"}]})


def test_every_shelf_has_a_rule() -> None:
    for shelf in SHELVES:
        assert shelf.off_tags or shelf.name_match, shelf.id
