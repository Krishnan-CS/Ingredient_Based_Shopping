"""A tiny stand-in for OFF's food.parquet, written with DuckDB (same column names and types we read)."""

from __future__ import annotations

from pathlib import Path

import duckdb

_NAME = "STRUCT(lang VARCHAR, text VARCHAR)[]"
_NUTRIMENT = 'STRUCT("name" VARCHAR, "value" FLOAT, "100g" FLOAT, serving FLOAT, unit VARCHAR)[]'


def _row(code: str, countries: list[str], obsolete: bool | None, name: str = "Test product") -> str:
    tags = ", ".join(f"'{c}'" for c in countries)
    obs = "NULL" if obsolete is None else str(obsolete).upper()
    return f"""SELECT '{code}' AS code, 'en' AS lang,
        [{{'lang': 'main', 'text': '{name}'}}]::{_NAME} AS product_name, []::{_NAME} AS generic_name,
        'Brand' AS brands, '100 g' AS quantity, '100' AS product_quantity, 'g' AS product_quantity_unit,
        [{{'lang': 'en', 'text': 'Sugar, salt'}}]::{_NAME} AS ingredients_text,
        '[{{"id":"en:sugar","text":"Sugar"}},{{"id":"en:salt","text":"salt"}}]' AS ingredients,
        ['en:sugar', 'en:salt']::VARCHAR[] AS ingredients_tags,
        ['en:vegan']::VARCHAR[] AS ingredients_analysis_tags,
        ['en:green-dot-india']::VARCHAR[] AS labels_tags,
        []::VARCHAR[] AS allergens_tags, []::VARCHAR[] AS traces_tags,
        [{{'name': 'sodium', 'value': 0.4, '100g': 0.4, 'serving': NULL, 'unit': 'g'}}]::{_NUTRIMENT} AS nutriments,
        '100g' AS nutrition_data_per, 4 AS nova_group, ['en:snacks']::VARCHAR[] AS categories_tags,
        [{tags}]::VARCHAR[] AS countries_tags, 3 AS unique_scans_n, 10::BIGINT AS popularity_key,
        1700000000::BIGINT AS last_modified_t, {obs}::BOOLEAN AS obsolete, 'ignored' AS link"""


def write_fixture(path: Path) -> Path:
    rows = [
        _row("0000000000002", ["en:india"], False),
        _row("0000000000001", ["en:france", "en:india"], None),
        _row("0000000000003", ["en:france"], False),
        _row("0000000000004", ["en:india"], True),
    ]
    duckdb.sql(f"COPY ({' UNION ALL '.join(rows)}) TO '{path}' (FORMAT parquet)")
    return path


_TYPES = {
    "code": "VARCHAR",
    "lang": "VARCHAR",
    "product_name": _NAME,
    "generic_name": _NAME,
    "brands": "VARCHAR",
    "quantity": "VARCHAR",
    "product_quantity": "VARCHAR",
    "product_quantity_unit": "VARCHAR",
    "ingredients_text": _NAME,
    "ingredients": "VARCHAR",
    "ingredients_tags": "VARCHAR[]",
    "ingredients_analysis_tags": "VARCHAR[]",
    "labels_tags": "VARCHAR[]",
    "allergens_tags": "VARCHAR[]",
    "traces_tags": "VARCHAR[]",
    "nutriments": _NUTRIMENT,
    "nutrition_data_per": "VARCHAR",
    "nova_group": "INTEGER",
    "categories_tags": "VARCHAR[]",
    "countries_tags": "VARCHAR[]",
    "unique_scans_n": "INTEGER",
    "popularity_key": "BIGINT",
    "last_modified_t": "BIGINT",
}


def product_row(code: str, name: str | None, tree: list[dict] | None, **extra: object) -> dict[str, object]:
    """An India extract row. `tree` is OFF's parsed ingredient list ({id, text, ingredients?})."""
    import json

    row: dict[str, object] = {
        "code": code,
        "lang": "en",
        "product_name": [{"lang": "main", "text": name}] if name else [],
        "generic_name": [],
        "brands": "Brand",
        "quantity": "100 g",
        "product_quantity": "100",
        "product_quantity_unit": "g",
        "ingredients_text": [{"lang": "main", "text": ", ".join(e["text"] for e in tree)}] if tree else [],
        "ingredients": json.dumps(tree) if tree is not None else None,
        "ingredients_tags": [],
        "ingredients_analysis_tags": [],
        "labels_tags": [],
        "allergens_tags": [],
        "traces_tags": [],
        "nutriments": [
            {"name": n, "value": v, "100g": v, "serving": None, "unit": "g"}
            for n, v in (
                ("energy-kcal", 450),
                ("proteins", 7),
                ("carbohydrates", 70),
                ("sugars", 20),
                ("fat", 15),
                ("saturated-fat", 7),
                ("sodium", 0.3),
            )
        ],
        "nutrition_data_per": "100g",
        "nova_group": 4,
        "categories_tags": ["en:snacks"],
        "countries_tags": ["en:india"],
        "unique_scans_n": 1,
        "popularity_key": 1,
        "last_modified_t": 1700000000,
    }
    row.update(extra)
    return row


def write_snapshot(
    directory: Path, rows: list[dict[str, object]], taxonomy: dict | None = None, obsolete: int = 0
) -> Path:
    """A snapshot directory as `off_export extract` writes it: india.parquet, meta.json, the taxonomy."""
    import gzip
    import json

    from app.ingest.off_export import TAXONOMY_FILE

    directory.mkdir(parents=True, exist_ok=True)
    source = directory / "rows.json"
    source.write_text(json.dumps(rows))
    columns = "{" + ", ".join(f"'{k}': '{v}'" for k, v in _TYPES.items()) + "}"
    duckdb.sql(
        f"COPY (SELECT * FROM read_json('{source}', format='array', columns={columns})) "
        f"TO '{directory / 'india.parquet'}' (FORMAT parquet)"
    )
    source.unlink()
    (directory / TAXONOMY_FILE).write_bytes(gzip.compress(json.dumps(taxonomy or {}).encode()))
    meta = {
        "source": "Open Food Facts",
        "exportedAt": f"{directory.name}T00:00:00Z",
        "counts": {"indiaTagged": len(rows) + obsolete, "obsolete": obsolete, "extracted": len(rows)},
    }
    (directory / "meta.json").write_text(json.dumps(meta))
    return directory
