"""Ingredients that also count as a plainer ingredient.

- `catalog.term.counts_as`: "Hydrogenated palm oil" counts as palm oil too (with palm oil's groups), so one label
  entry is in both hydrogenated fats and the palm oil group. Filled at load; empty until the catalog is reloaded.

Revision ID: 0006
Revises: 0005
Create Date: 2026-12-18
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import ARRAY

revision: str = "0006"
down_revision: str | None = "0005"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "term",
        sa.Column("counts_as", ARRAY(sa.Text), nullable=False, server_default=sa.text("'{}'::text[]")),
        schema="catalog",
    )


def downgrade() -> None:
    op.drop_column("term", "counts_as", schema="catalog")
