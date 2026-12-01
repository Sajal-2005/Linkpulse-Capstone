"""Pytest fixtures: a disposable PostgreSQL database per test session."""
from __future__ import annotations

import os
import uuid
from urllib.parse import urlsplit, urlunsplit

import psycopg
import pytest
from psycopg import sql

from app import create_app
from app.config import Settings
from app.db import apply_migrations, open_connection

ADMIN_URL = os.environ.get(
    "TEST_DATABASE_ADMIN_URL",
    os.environ.get("DATABASE_URL_ADMIN", "postgresql:///postgres"),
)


def _with_database(url: str, database: str) -> str:
    parts = urlsplit(url)
    if not parts.netloc:
        # Keep the three-slash form so libpq still uses the local socket.
        suffix = f"?{parts.query}" if parts.query else ""
        return f"{parts.scheme}:///{database}{suffix}"
    return urlunsplit((parts.scheme, parts.netloc, f"/{database}", parts.query, parts.fragment))


@pytest.fixture(scope="session")
def database_url() -> str:
    name = f"linkpulse_test_{uuid.uuid4().hex[:8]}"
    try:
        admin = psycopg.connect(ADMIN_URL, autocommit=True)
    except psycopg.OperationalError as exc:  # pragma: no cover
        pytest.skip(f"PostgreSQL is not available for tests: {exc}")
    with admin.cursor() as cur:
        cur.execute(sql.SQL("CREATE DATABASE {}").format(sql.Identifier(name)))
    admin.close()

    url = _with_database(ADMIN_URL, name)
    conn = open_connection(url)
    apply_migrations(conn)
    conn.close()
    yield url

    admin = psycopg.connect(ADMIN_URL, autocommit=True)
    with admin.cursor() as cur:
        cur.execute(
            "SELECT pg_terminate_backend(pid) FROM pg_stat_activity WHERE datname = %s",
            (name,),
        )
        cur.execute(sql.SQL("DROP DATABASE IF EXISTS {}").format(sql.Identifier(name)))
    admin.close()


@pytest.fixture
def settings(database_url: str) -> Settings:
    return Settings(
        database_url=database_url,
        app_version="1.0.0",
        git_sha="test-sha",
        build_date="2026-12-01T00:00:00Z",
        base_url="http://testserver",
        log_level="WARNING",
        log_format="text",
        auto_migrate=False,
        ip_hash_salt="pytest-salt",
        pool_min_size=1,
        pool_max_size=4,
        slug_length=7,
    )


@pytest.fixture
def app(settings: Settings):
    application = create_app(settings)
    application.config.update(TESTING=True)
    yield application
    application.extensions["db_pool"].close()


@pytest.fixture
def client(app):
    return app.test_client()


@pytest.fixture(autouse=True)
def clean_tables(database_url: str):
    yield
    with psycopg.connect(database_url) as conn:
        with conn.cursor() as cur:
            cur.execute("TRUNCATE clicks, links RESTART IDENTITY CASCADE")
        conn.commit()
