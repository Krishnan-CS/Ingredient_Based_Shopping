"""Userdata schema: anonymous preference profiles.

Revision ID: 0002
Revises: 0001
Create Date: 2026-12-08
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import ARRAY, UUID

revision: str = "0002"
down_revision: str | None = "0001"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

DIETS = "('none', 'vegetarian', 'eggetarian', 'vegan', 'jain')"


def upgrade() -> None:
    op.execute("CREATE SCHEMA userdata")
    op.create_table(
        "profile",
        sa.Column("id", UUID(as_uuid=True), primary_key=True),
        sa.Column("token_hash", sa.LargeBinary, nullable=False),
        sa.Column("account_id", UUID(as_uuid=True)),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        schema="userdata",
    )
    op.create_table(
        "profile_preference",
        sa.Column(
            "profile_id",
            UUID(as_uuid=True),
            sa.ForeignKey("userdata.profile.id", ondelete="CASCADE"),
            primary_key=True,
        ),
        sa.Column("diet", sa.Text),
        sa.Column("nutrition_goals", ARRAY(sa.Text), nullable=False, server_default="{}"),
        sa.CheckConstraint(f"diet in {DIETS}", name="profile_preference_diet"),
        schema="userdata",
    )
    op.create_table(
        "profile_term",
        sa.Column(
            "profile_id",
            UUID(as_uuid=True),
            sa.ForeignKey("userdata.profile.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("term_id", sa.Text, nullable=False),
        sa.Column("list", sa.Text, nullable=False),
        sa.Column("position", sa.Integer, nullable=False),
        sa.PrimaryKeyConstraint("profile_id", "term_id"),
        sa.CheckConstraint("list in ('avoid', 'limit', 'prefer')", name="profile_term_list"),
        schema="userdata",
    )


def downgrade() -> None:
    op.execute("DROP SCHEMA userdata CASCADE")
