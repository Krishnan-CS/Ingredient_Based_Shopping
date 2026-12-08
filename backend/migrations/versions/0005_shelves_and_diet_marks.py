"""Shelves and diet marks on catalog products.

- `shelves`: the shop-by shelves a product is on (spec: shelves), from src/data/curation/shelves.json.
- `diet_marks`: diet marks printed on the pack: "vegetarian" (green dot), "non-vegetarian" (brown dot),
  "vegan".

Both are filled at load; until the catalog is reloaded they are empty.

Revision ID: 0005
Revises: 0004
Create Date: 2026-12-08
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import ARRAY

revision: str = "0005"
down_revision: str | None = "0004"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

EMPTY_ARRAY = sa.text("'{}'::text[]")


def upgrade() -> None:
    for name in ("shelves", "diet_marks"):
        op.add_column(
            "product",
            sa.Column(name, ARRAY(sa.Text), nullable=False, server_default=EMPTY_ARRAY),
            schema="catalog",
        )
    op.create_index("product_shelves_gin", "product", ["shelves"], schema="catalog", postgresql_using="gin")


def downgrade() -> None:
    op.drop_index("product_shelves_gin", table_name="product", schema="catalog")
    op.drop_column("product", "diet_marks", schema="catalog")
    op.drop_column("product", "shelves", schema="catalog")
