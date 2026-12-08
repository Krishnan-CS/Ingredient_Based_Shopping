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
        "product_features",
    }
    assert set(insp.get_table_names(schema="userdata")) == {"profile", "profile_preference", "profile_term"}
    indexes = {ix["name"] for ix in insp.get_indexes("product", schema="catalog")}
    assert {
        "product_composition_gin",
        "product_text_hits_gin",
        "product_allergens_gin",
        "product_traces_gin",
        "product_category",
        "product_label_status",
    } <= indexes


def test_upgrade_is_idempotent(db_url: str, loader_db: Engine) -> None:
    before = sorted(inspect(loader_db).get_table_names(schema="catalog"))
    command.upgrade(alembic_config(db_url), "head")
    assert sorted(inspect(loader_db).get_table_names(schema="catalog")) == before
    with loader_db.connect() as conn:
        assert conn.execute(text("SELECT version_num FROM alembic_version")).scalar_one() == "0005"


def test_india_migration_downgrades_and_upgrades_with_the_sample_loaded(db_url: str, sample_db: Engine) -> None:
    """0004 can be reverted and re-applied on a database that holds the sample catalog and a profile."""
    with sample_db.begin() as conn:
        pid = _new_profile(conn)
        before = conn.execute(text("SELECT id, name, brand, category FROM catalog.product ORDER BY id")).all()
    cfg = alembic_config(db_url)
    try:
        command.downgrade(cfg, "0003")
        with sample_db.connect() as conn:
            assert conn.execute(text("SELECT version_num FROM alembic_version")).scalar_one() == "0003"
            assert (
                conn.execute(text("SELECT id, name, brand, category FROM catalog.product ORDER BY id")).all() == before
            )
            assert "product_features" not in inspect(sample_db).get_table_names(schema="catalog")
    finally:
        command.upgrade(cfg, "head")
    with sample_db.connect() as conn:
        assert conn.execute(text("SELECT count(*) FROM userdata.profile WHERE id = :id"), {"id": pid}).scalar_one() == 1
        assert len(before) == 35


def test_shelves_migration_downgrades_and_upgrades(db_url: str, sample_db: Engine) -> None:
    """0005 can be reverted and re-applied with the sample catalog loaded."""
    cfg = alembic_config(db_url)
    columns = lambda: {c["name"] for c in inspect(sample_db).get_columns("product", schema="catalog")}  # noqa: E731
    try:
        command.downgrade(cfg, "0004")
        assert not {"shelves", "diet_marks"} & columns()
    finally:
        command.upgrade(cfg, "head")
    assert {"shelves", "diet_marks"} <= columns()
    indexes = {i["name"] for i in inspect(sample_db).get_indexes("product", schema="catalog")}
    assert "product_shelves_gin" in indexes
    with sample_db.connect() as conn:
        assert conn.execute(text("SELECT count(*) FROM catalog.product")).scalar_one() == 35


def test_api_role_can_read_product_features(sample_db: Engine, api_db: Engine) -> None:
    with api_db.connect() as conn:
        assert conn.execute(text("SELECT count(*) FROM catalog.product_features")).scalar_one() == 35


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
