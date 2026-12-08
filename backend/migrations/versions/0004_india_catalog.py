"""India catalog: label status, unrecognised entries, allergens/traces, diets, NOVA, popularity, features.

- Products may now lack a brand, a category or a net quantity (the API shows "Unknown brand" / "Other").
- `product_features` holds the per-product inputs of the recommendation score, precomputed at load.
- `catalog_load` records the snapshot loaded and the run summary.

Downgrade fills a missing brand or category with the API's defaults and deletes products without a net
quantity, which the older schema cannot hold; reload the sample afterwards (`--source sample`).

Revision ID: 0004
Revises: 0003
Create Date: 2026-12-08
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import ARRAY, JSONB

revision: str = "0004"
down_revision: str | None = "0003"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

DIETS = ("vegetarian", "eggetarian", "vegan", "jain")
GOALS = ("low_sugar", "low_sodium", "low_sat_fat", "high_protein", "high_fibre")
EMPTY_ARRAY = sa.text("'{}'::text[]")


def upgrade() -> None:
    for column in ("brand", "category", "net_qty_value", "net_qty_unit"):
        op.alter_column("product", column, nullable=True, schema="catalog")
    add = lambda column: op.add_column("product", column, schema="catalog")  # noqa: E731
    add(sa.Column("label_status", sa.Text, nullable=False, server_default="complete"))
    add(sa.Column("nutrition_complete", sa.Boolean, nullable=False, server_default=sa.true()))
    for name in ("text_hits", "allergens", "traces", "off_categories"):
        add(sa.Column(name, ARRAY(sa.Text), nullable=False, server_default=EMPTY_ARRAY))
    for diet in DIETS:
        add(sa.Column(f"diet_{diet}", sa.Text, nullable=False, server_default="unknown"))
    add(sa.Column("nova_group", sa.SmallInteger))
    add(sa.Column("popularity", sa.Integer))
    add(sa.Column("unrecognised", JSONB, nullable=False, server_default=sa.text("'[]'::jsonb")))
    op.create_check_constraint(
        "product_label_status", "product", "label_status in ('complete', 'partial', 'missing')", schema="catalog"
    )
    for diet in DIETS:
        op.create_check_constraint(
            f"product_diet_{diet}", "product", f"diet_{diet} in ('yes', 'no', 'unknown')", schema="catalog"
        )
    op.create_check_constraint("product_nova_group", "product", "nova_group between 1 and 4", schema="catalog")
    for name in ("text_hits", "allergens", "traces"):
        op.create_index(f"product_{name}_gin", "product", [name], schema="catalog", postgresql_using="gin")
    op.create_index("product_category", "product", ["category"], schema="catalog")
    op.create_index("product_label_status", "product", ["label_status"], schema="catalog")

    op.create_table(
        "product_features",
        sa.Column("product_id", sa.Text, sa.ForeignKey("catalog.product.id", ondelete="CASCADE"), primary_key=True),
        sa.Column("eligible_base", sa.Boolean, nullable=False),
        *(sa.Column(f"goal_{goal}", sa.SmallInteger) for goal in GOALS),
        *(sa.CheckConstraint(f"goal_{goal} between -1 and 1", name=f"features_goal_{goal}") for goal in GOALS),
        schema="catalog",
    )
    op.execute("ALTER TABLE catalog.product_features OWNER TO ibs_loader")
    op.execute("GRANT SELECT ON catalog.product_features TO ibs_api")

    op.add_column("catalog_load", sa.Column("snapshot", sa.Text), schema="catalog")
    op.add_column("catalog_load", sa.Column("summary", JSONB), schema="catalog")


def downgrade() -> None:
    op.drop_column("catalog_load", "summary", schema="catalog")
    op.drop_column("catalog_load", "snapshot", schema="catalog")
    op.drop_table("product_features", schema="catalog")
    for name in ("label_status", "category", "traces_gin", "allergens_gin", "text_hits_gin"):
        op.drop_index(f"product_{name}", table_name="product", schema="catalog")
    for name in ("nova_group", *(f"diet_{d}" for d in DIETS), "label_status"):
        op.drop_constraint(f"product_{name}", "product", schema="catalog")
    for name in (
        "unrecognised",
        "popularity",
        "nova_group",
        *(f"diet_{d}" for d in DIETS),
        "off_categories",
        "traces",
        "allergens",
        "text_hits",
        "nutrition_complete",
        "label_status",
    ):
        op.drop_column("product", name, schema="catalog")
    op.execute("UPDATE catalog.product SET brand = 'Unknown brand' WHERE brand IS NULL")
    op.execute("UPDATE catalog.product SET category = 'Other' WHERE category IS NULL")
    op.execute("DELETE FROM catalog.product WHERE net_qty_value IS NULL OR net_qty_unit IS NULL")
    for column in ("brand", "category", "net_qty_value", "net_qty_unit"):
        op.alter_column("product", column, nullable=False, schema="catalog")
