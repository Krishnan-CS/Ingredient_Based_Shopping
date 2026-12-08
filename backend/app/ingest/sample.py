"""The bundled sample catalog: src/data/vocabulary.json + src/data/products.json."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from app.settings import get_settings


def read_sample(data_dir: Path | None = None) -> dict[str, Any]:
    d = data_dir or get_settings().data_dir
    return {
        "vocabulary": json.loads((d / "vocabulary.json").read_text(encoding="utf-8")),
        "products": json.loads((d / "products.json").read_text(encoding="utf-8")),
    }
