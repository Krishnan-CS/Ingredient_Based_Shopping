"""Roles: ibs_loader owns the catalog; ibs_api reads the catalog and reads/writes userdata.

The API connects as ibs_api, so catalog data cannot be changed over HTTP even by a bug.
Roles are cluster-wide, so this migration creates them only if they do not exist yet.
ibs_api's password comes from API_DB_PASSWORD.

Revision ID: 0003
Revises: 0002
Create Date: 2026-12-08
"""

from __future__ import annotations

import os
from collections.abc import Sequence

from alembic import op

revision: str = "0003"
down_revision: str | None = "0002"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def _literal(value: str) -> str:
    return "'" + value.replace("'", "''") + "'"


def upgrade() -> None:
    password = os.environ.get("API_DB_PASSWORD", "ibs_api")
    op.execute(
        """
        DO $$
        BEGIN
          IF NOT EXISTS (SELECT FROM pg_roles WHERE rolname = 'ibs_loader') THEN
            CREATE ROLE ibs_loader NOLOGIN;
          END IF;
          IF NOT EXISTS (SELECT FROM pg_roles WHERE rolname = 'ibs_api') THEN
            CREATE ROLE ibs_api LOGIN;
          END IF;
        END $$;
        """
    )
    op.execute(f"ALTER ROLE ibs_api WITH LOGIN PASSWORD {_literal(password)}")
    # The migrating user (the catalog's actual operator) acts as ibs_loader.
    op.execute("GRANT ibs_loader TO CURRENT_USER")

    op.execute("ALTER SCHEMA catalog OWNER TO ibs_loader")
    for table in ("term", "term_synonym", "group_member", "catalog_load", "product", "offer", "term_count"):
        op.execute(f"ALTER TABLE catalog.{table} OWNER TO ibs_loader")
    op.execute("ALTER SEQUENCE catalog.catalog_load_id_seq OWNER TO ibs_loader")
    op.execute("ALTER SEQUENCE catalog.offer_id_seq OWNER TO ibs_loader")

    op.execute("REVOKE ALL ON SCHEMA catalog FROM PUBLIC")
    op.execute("REVOKE ALL ON SCHEMA userdata FROM PUBLIC")
    op.execute("GRANT USAGE ON SCHEMA catalog TO ibs_api")
    op.execute("GRANT SELECT ON ALL TABLES IN SCHEMA catalog TO ibs_api")
    op.execute("ALTER DEFAULT PRIVILEGES FOR ROLE ibs_loader IN SCHEMA catalog GRANT SELECT ON TABLES TO ibs_api")
    op.execute("ALTER DEFAULT PRIVILEGES IN SCHEMA catalog GRANT SELECT ON TABLES TO ibs_api")

    op.execute("GRANT USAGE ON SCHEMA userdata TO ibs_api")
    op.execute("GRANT SELECT, INSERT, UPDATE, DELETE ON ALL TABLES IN SCHEMA userdata TO ibs_api")
    op.execute("ALTER DEFAULT PRIVILEGES IN SCHEMA userdata GRANT SELECT, INSERT, UPDATE, DELETE ON TABLES TO ibs_api")


def downgrade() -> None:
    op.execute("REVOKE ALL ON ALL TABLES IN SCHEMA userdata FROM ibs_api")
    op.execute("REVOKE ALL ON SCHEMA userdata FROM ibs_api")
    op.execute("ALTER DEFAULT PRIVILEGES IN SCHEMA userdata REVOKE ALL ON TABLES FROM ibs_api")
    op.execute("ALTER DEFAULT PRIVILEGES IN SCHEMA catalog REVOKE ALL ON TABLES FROM ibs_api")
    op.execute("ALTER DEFAULT PRIVILEGES FOR ROLE ibs_loader IN SCHEMA catalog REVOKE ALL ON TABLES FROM ibs_api")
    op.execute("REVOKE ALL ON ALL TABLES IN SCHEMA catalog FROM ibs_api")
    op.execute("REVOKE ALL ON SCHEMA catalog FROM ibs_api")
    for table in ("term", "term_synonym", "group_member", "catalog_load", "product", "offer", "term_count"):
        op.execute(f"ALTER TABLE catalog.{table} OWNER TO CURRENT_USER")
    op.execute("ALTER SCHEMA catalog OWNER TO CURRENT_USER")
    # Roles are cluster-wide and may be used by other databases (e.g. ibs_test), so they are not dropped.
