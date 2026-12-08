"""Catalog schema: vocabulary, products, offers, term counts, load runs.

Revision ID: 0001
Revises:
Create Date: 2026-12-08
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import ARRAY, JSONB

revision: str = "0001"
down_revision: str | None = None
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.execute("CREATE SCHEMA catalog")
    op.create_table(
        "term",
        sa.Column("id", sa.Text, primary_key=True),
        sa.Column("kind", sa.Text, nullable=False),
        sa.Column("name", sa.Text, nullable=False),
        sa.Column("synonyms", ARRAY(sa.Text), nullable=False, server_default="{}"),
        sa.Column("rationale", sa.Text),
        sa.Column("position", sa.Integer, nullable=False),
        sa.CheckConstraint("kind in ('ingredient', 'group')", name="term_kind"),
        schema="catalog",
    )
    op.create_table(
        "term_synonym",
        sa.Column("normalized", sa.Text, primary_key=True),
        sa.Column("term_id", sa.Text, sa.ForeignKey("catalog.term.id", ondelete="CASCADE"), nullable=False),
        schema="catalog",
    )
    op.create_table(
        "group_member",
        sa.Column("group_id", sa.Text, sa.ForeignKey("catalog.term.id", ondelete="CASCADE"), nullable=False),
        sa.Column("ingredient_id", sa.Text, sa.ForeignKey("catalog.term.id", ondelete="CASCADE"), nullable=False),
        sa.Column("position", sa.Integer, nullable=False),
        sa.PrimaryKeyConstraint("group_id", "ingredient_id"),
        schema="catalog",
    )
    op.create_table(
        "catalog_load",
        sa.Column("id", sa.BigInteger, primary_key=True, autoincrement=True),
        sa.Column("source", sa.Text, nullable=False),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("finished_at", sa.DateTime(timezone=True)),
        sa.Column("product_count", sa.Integer),
        sa.Column("status", sa.Text, nullable=False),
        sa.CheckConstraint("status in ('running', 'succeeded', 'failed')", name="catalog_load_status"),
        schema="catalog",
    )
    op.create_table(
        "product",
        sa.Column("id", sa.Text, primary_key=True),
        sa.Column("gtin", sa.Text, unique=True),
        sa.Column("name", sa.Text, nullable=False),
        sa.Column("brand", sa.Text, nullable=False),
        sa.Column("category", sa.Text, nullable=False),
        sa.Column("net_qty_value", sa.Float, nullable=False),
        sa.Column("net_qty_unit", sa.Text, nullable=False),
        sa.Column("nutrition_basis", sa.Text, nullable=False),
        *(
            sa.Column(name, sa.Float)
            for name in (
                "energy_kcal",
                "protein_g",
                "carbs_g",
                "total_sugars_g",
                "fat_g",
                "sat_fat_g",
                "sodium_mg",
                "added_sugars_g",
                "trans_fat_g",
                "fibre_g",
                "cholesterol_mg",
            )
        ),
        sa.Column("ingredients", JSONB, nullable=False),
        sa.Column("composition", ARRAY(sa.Text), nullable=False),
        sa.Column("notes", sa.Text),
        sa.Column("provenance_source", sa.Text),
        sa.Column("provenance_url", sa.Text),
        sa.Column("fetched_at", sa.Text),
        sa.Column("load_id", sa.BigInteger, sa.ForeignKey("catalog.catalog_load.id"), nullable=False),
        sa.CheckConstraint("net_qty_unit in ('g', 'ml', 'pieces')", name="product_net_qty_unit"),
        sa.CheckConstraint("nutrition_basis in ('100g', '100ml')", name="product_nutrition_basis"),
        schema="catalog",
    )
    # Include/exclude filtering: composition @> :include AND NOT composition && :exclude
    op.create_index("product_composition_gin", "product", ["composition"], schema="catalog", postgresql_using="gin")
    op.create_index("product_name_id", "product", ["name", "id"], schema="catalog")
    op.create_table(
        "offer",
        sa.Column("id", sa.BigInteger, primary_key=True, autoincrement=True),
        sa.Column("product_id", sa.Text, sa.ForeignKey("catalog.product.id", ondelete="CASCADE"), nullable=False),
        sa.Column("position", sa.Integer, nullable=False),
        sa.Column("source", sa.Text, nullable=False),
        sa.Column("price_inr", sa.Float, nullable=False),
        sa.Column("mrp_inr", sa.Float),
        sa.Column("url", sa.Text),
        sa.Column("available", sa.Boolean),
        sa.Column("updated_at", sa.Text),
        schema="catalog",
    )
    op.create_index("offer_product", "offer", ["product_id"], schema="catalog")
    op.create_table(
        "term_count",
        sa.Column("term_id", sa.Text, primary_key=True),
        sa.Column("products", sa.Integer, nullable=False),
        schema="catalog",
    )


def downgrade() -> None:
    op.execute("DROP SCHEMA catalog CASCADE")
