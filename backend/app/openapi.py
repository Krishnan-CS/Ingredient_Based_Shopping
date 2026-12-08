"""Write the API's OpenAPI document to a file (no database needed).

python -m app.openapi ../src/api/openapi.json
"""

from __future__ import annotations

import json
import sys
from typing import Any

from sqlalchemy import create_engine


def openapi_document() -> dict[str, Any]:
    from app.main import create_app

    # The engine is never connected: building the schema needs no database.
    return create_app(create_engine("postgresql+psycopg://unused@localhost/unused")).openapi()


def render() -> str:
    return json.dumps(openapi_document(), indent=2, sort_keys=True, ensure_ascii=False) + "\n"


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit("usage: python -m app.openapi <output.json>")
    with open(sys.argv[1], "w", encoding="utf-8") as f:
        f.write(render())
    print(f"Wrote {sys.argv[1]}")
