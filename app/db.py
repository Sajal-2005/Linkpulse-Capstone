"""Database access, connection lifecycle and migration runner.

The application talks to PostgreSQL through psycopg 3.  A small connection pool
lives on the Flask application object, so gunicorn workers each keep a bounded
number of connections.  Migrations are ordinary numbered SQL files applied
under a PostgreSQL advisory lock, which keeps concurrent workers safe when the
platform starts several replicas at once.
"""
from __future__ import annotations

import logging
import time
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

import psycopg
from psycopg.rows import dict_row
from psycopg_pool import ConnectionPool

from .config import Settings

log = logging.getLogger("linkpulse.db")

MIGRATIONS_DIR = Path(__file__).resolve().parent.parent / "migrations"
ADVISORY_LOCK_KEY = 730_114


def open_connection(dsn: str) -> psycopg.Connection:
    """Open one connection with dictionary rows and sane session settings."""
    conn = psycopg.connect(dsn, row_factory=dict_row, connect_timeout=10)
    with conn.cursor() as cur:
        cur.execute("SET TIME ZONE 'UTC'")
        cur.execute("SET statement_timeout = '15s'")
    conn.commit()
    return conn


def build_pool(settings: Settings) -> ConnectionPool:
    pool = ConnectionPool(
        conninfo=settings.database_url,
        min_size=settings.pool_min_size,
        max_size=settings.pool_max_size,
        kwargs={"row_factory": dict_row, "connect_timeout": 10},
        open=False,
        name="linkpulse",
    )
    pool.open(wait=True, timeout=30)
    with pool.connection() as conn:
        with conn.cursor() as cur:
            cur.execute("SET TIME ZONE 'UTC'")
            cur.execute("SET statement_timeout = '15s'")
        conn.commit()
    return pool


def wait_for_database(dsn: str, attempts: int = 30, delay: float = 2.0) -> None:
    """Block until PostgreSQL accepts a connection; used by container startup."""
    last_error: Exception | None = None
    for attempt in range(1, attempts + 1):
        try:
            with psycopg.connect(dsn, connect_timeout=5) as conn, conn.cursor() as cur:
                cur.execute("SELECT 1")
            log.info("database ready attempt=%s", attempt)
            return
        except psycopg.Error as exc:  # pragma: no cover - exercised in compose
            last_error = exc
            log.warning("database not ready attempt=%s error=%s", attempt, exc)
            time.sleep(delay)
    raise RuntimeError(f"database did not become ready: {last_error}")


def _migration_files() -> list[Path]:
    return sorted(p for p in MIGRATIONS_DIR.glob("*.sql") if p.is_file())


def apply_migrations(conn: psycopg.Connection) -> list[str]:
    """Apply pending migrations once, inside an advisory lock.

    Returns the names of the files applied in this call.
    """
    applied: list[str] = []
    with conn.cursor() as cur:
        cur.execute("SELECT pg_advisory_lock(%s)", (ADVISORY_LOCK_KEY,))
        try:
            cur.execute(
                """
                CREATE TABLE IF NOT EXISTS schema_migrations (
                    filename   TEXT PRIMARY KEY,
                    applied_at TIMESTAMPTZ NOT NULL DEFAULT now()
                )
                """
            )
            cur.execute("SELECT filename FROM schema_migrations")
            done = {row["filename"] for row in cur.fetchall()}
            for path in _migration_files():
                if path.name in done:
                    continue
                log.info("applying migration %s", path.name)
                cur.execute(path.read_text(encoding="utf-8"))
                cur.execute(
                    "INSERT INTO schema_migrations (filename) VALUES (%s)",
                    (path.name,),
                )
                applied.append(path.name)
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            cur.execute("SELECT pg_advisory_unlock(%s)", (ADVISORY_LOCK_KEY,))
            conn.commit()
    return applied


@contextmanager
def connection(app) -> Iterator[psycopg.Connection]:
    """Borrow a pooled connection and always return it."""
    pool: ConnectionPool = app.extensions["db_pool"]
    with pool.connection() as conn:
        yield conn


def init_app(app, settings: Settings) -> None:
    app.extensions["db_pool"] = build_pool(settings)
    if settings.auto_migrate:
        with app.extensions["db_pool"].connection() as conn:
            applied = apply_migrations(conn)
        if applied:
            log.info("migrations applied count=%s", len(applied))
    else:
        log.info("automatic migrations disabled")
