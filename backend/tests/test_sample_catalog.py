"""The bundled sample catalog validates the same way in Python as in TypeScript."""

from __future__ import annotations

from app.domain.catalog import validate_catalog
from app.ingest.sample import read_sample


def test_sample_catalog_is_valid() -> None:
    result = validate_catalog(read_sample())
    assert [e.message for e in result.errors] == []
    assert len(result.products) == 35
