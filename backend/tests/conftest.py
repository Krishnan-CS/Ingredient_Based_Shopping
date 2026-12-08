"""Test setup. Tests that need a database run against a real PostgreSQL database (DATABASE_URL_TEST),
which is created if missing and migrated once per session. Each test starts from empty tables."""

from __future__ import annotations

import os
from collections.abc import Iterator

import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import Engine, create_engine, make_url, text

from app.settings import REPO_ROOT

DEFAULT_TEST_URL = "postgresql+psycopg://ibs:ibs@localhost:5432/ibs_test"
API_PASSWORD = os.environ.get("API_DB_PASSWORD", "ibs_api")


def _test_url() -> str:
    return os.environ.get("DATABASE_URL_TEST") or DEFAULT_TEST_URL


def _ensure_database(url: str) -> None:
    target = make_url(url)
    admin = create_engine(target.set(database="postgres"), isolation_level="AUTOCOMMIT")
    try:
        with admin.connect() as conn:
            exists = conn.execute(text("SELECT 1 FROM pg_database WHERE datname = :n"), {"n": target.database}).first()
            if not exists:
                conn.execute(text(f'CREATE DATABASE "{target.database}"'))
    except Exception as e:  # pragma: no cover - environment problem, not a test failure
        pytest.skip(f"PostgreSQL not reachable at {target.render_as_string(hide_password=True)}: {e}")
    finally:
        admin.dispose()


def alembic_config(url: str) -> Config:
    cfg = Config(str(REPO_ROOT / "backend" / "alembic.ini"))
    cfg.attributes["url"] = url
    cfg.attributes["configure_logger"] = False
    return cfg


@pytest.fixture(scope="session")
def db_url() -> str:
    url = _test_url()
    _ensure_database(url)
    command.upgrade(alembic_config(url), "head")
    return url


@pytest.fixture(scope="session")
def loader_db(db_url: str) -> Iterator[Engine]:
    """Engine connected as the catalog owner (what migrations and the loader use)."""
    engine = create_engine(db_url)
    yield engine
    engine.dispose()


@pytest.fixture(scope="session")
def api_db(db_url: str) -> Iterator[Engine]:
    """Engine connected as the restricted ibs_api role (what the API uses)."""
    url = make_url(db_url).set(username="ibs_api", password=API_PASSWORD)
    engine = create_engine(url)
    yield engine
    engine.dispose()


TABLES = (
    "userdata.profile_term, userdata.profile_preference, userdata.profile, "
    "catalog.offer, catalog.product_features, catalog.product, catalog.term_count, catalog.group_member, "
    "catalog.term_synonym, catalog.term, catalog.catalog_load"
)


@pytest.fixture
def clean_db(loader_db: Engine) -> Engine:
    """Empty every table before the test."""
    with loader_db.begin() as conn:
        conn.execute(text(f"TRUNCATE {TABLES} RESTART IDENTITY CASCADE"))
    return loader_db


@pytest.fixture
def sample_db(clean_db: Engine) -> Engine:
    """Empty tables, then the sample catalog loaded."""
    from app.ingest.load import load_catalog
    from app.ingest.sample import read_sample

    load_catalog(clean_db, read_sample(), "sample")
    return clean_db


@pytest.fixture
def client(sample_db: Engine, api_db: Engine):  # type: ignore[no-untyped-def]
    """API client connected as ibs_api, with the sample catalog loaded."""
    from fastapi.testclient import TestClient

    from app.main import create_app

    with TestClient(create_app(api_db), raise_server_exceptions=False) as c:
        yield c


@pytest.fixture
def india_db(clean_db: Engine, tmp_path_factory: pytest.TempPathFactory) -> Engine:
    """Empty tables, then a small India snapshot (tests/test_load_india.py, rows_v1) loaded."""
    from app.ingest.load import load_build

    from .test_load_india import build_from, rows_v1

    load_build(clean_db, build_from(tmp_path_factory.mktemp("snap"), "2026-12-01", rows_v1()))
    return clean_db


@pytest.fixture
def india_client(india_db: Engine, api_db: Engine):  # type: ignore[no-untyped-def]
    """API client with the small India snapshot loaded."""
    from fastapi.testclient import TestClient

    from app.main import create_app

    with TestClient(create_app(api_db), raise_server_exceptions=False) as c:
        yield c
