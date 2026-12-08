"""Table definitions (SQLAlchemy Core). The schema itself is created by Alembic migrations.

Two schemas keep catalog data and user data apart:
- ``catalog``: rebuilt by the loader, read-only to the API role.
- ``userdata``: preference profiles, never touched by the loader.
"""

from __future__ import annotations

from sqlalchemy import (
    BigInteger,
    Boolean,
    CheckConstraint,
    Column,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    LargeBinary,
    MetaData,
    PrimaryKeyConstraint,
    Table,
    Text,
    func,
)
from sqlalchemy.dialects.postgresql import ARRAY, JSONB, UUID

metadata = MetaData()

# --- catalog ---------------------------------------------------------------

term = Table(
    "term",
    metadata,
    Column("id", Text, primary_key=True),
    Column("kind", Text, nullable=False),
    Column("name", Text, nullable=False),
    Column("synonyms", ARRAY(Text), nullable=False, server_default="{}"),
    Column("rationale", Text),
    Column("position", Integer, nullable=False),
    CheckConstraint("kind in ('ingredient', 'group')", name="term_kind"),
    schema="catalog",
)

term_synonym = Table(
    "term_synonym",
    metadata,
    Column("normalized", Text, primary_key=True),
    Column("term_id", Text, ForeignKey("catalog.term.id", ondelete="CASCADE"), nullable=False),
    schema="catalog",
)

group_member = Table(
    "group_member",
    metadata,
    Column("group_id", Text, ForeignKey("catalog.term.id", ondelete="CASCADE"), nullable=False),
    Column("ingredient_id", Text, ForeignKey("catalog.term.id", ondelete="CASCADE"), nullable=False),
    Column("position", Integer, nullable=False),
    PrimaryKeyConstraint("group_id", "ingredient_id"),
    schema="catalog",
)

catalog_load = Table(
    "catalog_load",
    metadata,
    Column("id", BigInteger, primary_key=True, autoincrement=True),
    Column("source", Text, nullable=False),
    Column("started_at", DateTime(timezone=True), nullable=False, server_default=func.now()),
    Column("finished_at", DateTime(timezone=True)),
    Column("product_count", Integer),
    Column("status", Text, nullable=False),
    CheckConstraint("status in ('running', 'succeeded', 'failed')", name="catalog_load_status"),
    schema="catalog",
)

product = Table(
    "product",
    metadata,
    Column("id", Text, primary_key=True),
    Column("gtin", Text, unique=True),
    Column("name", Text, nullable=False),
    Column("brand", Text, nullable=False),
    Column("category", Text, nullable=False),
    Column("net_qty_value", Float, nullable=False),
    Column("net_qty_unit", Text, nullable=False),
    Column("nutrition_basis", Text, nullable=False),
    # One fixed unit per column; NULL means unknown, never 0.
    Column("energy_kcal", Float),
    Column("protein_g", Float),
    Column("carbs_g", Float),
    Column("total_sugars_g", Float),
    Column("fat_g", Float),
    Column("sat_fat_g", Float),
    Column("sodium_mg", Float),
    Column("added_sugars_g", Float),
    Column("trans_fat_g", Float),
    Column("fibre_g", Float),
    Column("cholesterol_mg", Float),
    Column("ingredients", JSONB, nullable=False),
    Column("composition", ARRAY(Text), nullable=False),
    Column("notes", Text),
    Column("provenance_source", Text),
    Column("provenance_url", Text),
    Column("fetched_at", Text),
    Column("load_id", BigInteger, ForeignKey("catalog.catalog_load.id"), nullable=False),
    CheckConstraint("net_qty_unit in ('g', 'ml', 'pieces')", name="product_net_qty_unit"),
    CheckConstraint("nutrition_basis in ('100g', '100ml')", name="product_nutrition_basis"),
    schema="catalog",
)

offer = Table(
    "offer",
    metadata,
    Column("id", BigInteger, primary_key=True, autoincrement=True),
    Column("product_id", Text, ForeignKey("catalog.product.id", ondelete="CASCADE"), nullable=False),
    Column("position", Integer, nullable=False),
    Column("source", Text, nullable=False),
    Column("price_inr", Float, nullable=False),
    Column("mrp_inr", Float),
    Column("url", Text),
    Column("available", Boolean),
    Column("updated_at", Text),
    schema="catalog",
)

term_count = Table(
    "term_count",
    metadata,
    Column("term_id", Text, primary_key=True),
    Column("products", Integer, nullable=False),
    schema="catalog",
)

# --- userdata --------------------------------------------------------------

profile = Table(
    "profile",
    metadata,
    Column("id", UUID(as_uuid=True), primary_key=True),
    Column("token_hash", LargeBinary, nullable=False),
    # Reserved for a later accounts change: an anonymous profile can be linked to an account.
    Column("account_id", UUID(as_uuid=True)),
    Column("created_at", DateTime(timezone=True), nullable=False, server_default=func.now()),
    Column("updated_at", DateTime(timezone=True), nullable=False, server_default=func.now()),
    schema="userdata",
)

DIETS = ("none", "vegetarian", "eggetarian", "vegan", "jain")
GOALS = ("low-sugar", "low-sodium", "low-sat-fat", "high-protein", "high-fibre")
TERM_LISTS = ("avoid", "limit", "prefer")

profile_preference = Table(
    "profile_preference",
    metadata,
    Column("profile_id", UUID(as_uuid=True), ForeignKey("userdata.profile.id", ondelete="CASCADE"), primary_key=True),
    Column("diet", Text),
    Column("nutrition_goals", ARRAY(Text), nullable=False, server_default="{}"),
    CheckConstraint(f"diet in {DIETS}", name="profile_preference_diet"),
    schema="userdata",
)

profile_term = Table(
    "profile_term",
    metadata,
    Column("profile_id", UUID(as_uuid=True), ForeignKey("userdata.profile.id", ondelete="CASCADE"), nullable=False),
    # Validated against the vocabulary on write, not a foreign key: a catalog reload must never block or break profiles.
    Column("term_id", Text, nullable=False),
    Column("list", Text, nullable=False),
    Column("position", Integer, nullable=False),
    # One row per (profile, term): a term can be in only one of avoid / limit / prefer.
    PrimaryKeyConstraint("profile_id", "term_id"),
    CheckConstraint(f"list in {TERM_LISTS}", name="profile_term_list"),
    schema="userdata",
)
