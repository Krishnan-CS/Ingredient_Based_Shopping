"""Migrations, the userdata constraints, and database roles."""

from __future__ import annotations

import uuid

import pytest
from alembic import command
from sqlalchemy import Engine, inspect, text
from sqlalchemy.exc import IntegrityError, ProgrammingError

from tests.conftest import alembic_config


def test_upgrade_creates_both_schemas(loader_db: Engine) -> None:
    insp = inspect(loader_db)
    assert set(insp.get_table_names(schema="catalog")) == {
        "term",
        "term_synonym",
        "group_member",
        "catalog_load",
        "product",
        "offer",
        "term_count",
    }
    assert set(insp.get_table_names(schema="userdata")) == {"profile", "profile_preference", "profile_term"}
    indexes = {ix["name"] for ix in insp.get_indexes("product", schema="catalog")}
    assert "product_composition_gin" in indexes


def test_upgrade_is_idempotent(db_url: str, loader_db: Engine) -> None:
    before = sorted(inspect(loader_db).get_table_names(schema="catalog"))
    command.upgrade(alembic_config(db_url), "head")
    assert sorted(inspect(loader_db).get_table_names(schema="catalog")) == before
    with loader_db.connect() as conn:
        assert conn.execute(text("SELECT version_num FROM alembic_version")).scalar_one() == "0003"


def _new_profile(conn) -> uuid.UUID:  # type: ignore[no-untyped-def]
    pid = uuid.uuid4()
    conn.execute(text("INSERT INTO userdata.profile (id, token_hash) VALUES (:id, '\\x00')"), {"id": pid})
    return pid


def test_term_cannot_be_in_two_lists(clean_db: Engine) -> None:
    with pytest.raises(IntegrityError), clean_db.begin() as conn:
        pid = _new_profile(conn)
        conn.execute(
            text("INSERT INTO userdata.profile_term VALUES (:p, 'sugar', 'avoid', 0), (:p, 'sugar', 'prefer', 1)"),
            {"p": pid},
        )


def test_deleting_profile_cascades(clean_db: Engine) -> None:
    with clean_db.begin() as conn:
        pid = _new_profile(conn)
        conn.execute(
            text("INSERT INTO userdata.profile_preference (profile_id, diet) VALUES (:p, 'vegan')"), {"p": pid}
        )
        conn.execute(text("INSERT INTO userdata.profile_term VALUES (:p, 'sugar', 'avoid', 0)"), {"p": pid})
        conn.execute(text("DELETE FROM userdata.profile WHERE id = :p"), {"p": pid})
        assert conn.execute(text("SELECT count(*) FROM userdata.profile_term")).scalar_one() == 0
        assert conn.execute(text("SELECT count(*) FROM userdata.profile_preference")).scalar_one() == 0


def test_api_role_cannot_write_catalog(clean_db: Engine, api_db: Engine) -> None:
    with pytest.raises(ProgrammingError, match="permission denied"), api_db.begin() as conn:
        conn.execute(text("INSERT INTO catalog.catalog_load (source, status) VALUES ('x', 'running')"))


def test_api_role_can_read_catalog_and_write_userdata(clean_db: Engine, api_db: Engine) -> None:
    with api_db.begin() as conn:
        conn.execute(text("SELECT count(*) FROM catalog.product")).scalar_one()
        pid = _new_profile(conn)
        conn.execute(text("DELETE FROM userdata.profile WHERE id = :p"), {"p": pid})
