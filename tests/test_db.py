"""Schema, migration idempotency and database integrity."""
import psycopg

from app.db import apply_migrations, open_connection


def test_migrations_are_idempotent(database_url):
    conn = open_connection(database_url)
    assert apply_migrations(conn) == []
    with conn.cursor() as cur:
        cur.execute("SELECT filename FROM schema_migrations ORDER BY filename")
        applied = [row["filename"] for row in cur.fetchall()]
    conn.close()
    assert applied == ["001_init.sql", "002_indexes.sql", "003_updated_at.sql"]


def test_schema_has_expected_columns(database_url):
    with psycopg.connect(database_url) as conn, conn.cursor() as cur:
        cur.execute(
            """
                SELECT column_name FROM information_schema.columns
                WHERE table_name = 'links' ORDER BY ordinal_position
                """
        )
        columns = [row[0] for row in cur.fetchall()]
    assert columns == [
        "id", "slug", "target_url", "title", "is_active", "created_at", "updated_at",
    ]


def test_update_trigger_refreshes_timestamp(client, database_url):
    client.post(
        "/api/links", json={"target_url": "https://example.com/t", "slug": "touch"}
    )
    with psycopg.connect(database_url) as conn, conn.cursor() as cur:
        cur.execute("SELECT updated_at FROM links WHERE slug = 'touch'")
        before = cur.fetchone()[0]
    client.patch("/api/links/touch", json={"title": "Touched"})
    with psycopg.connect(database_url) as conn, conn.cursor() as cur:
        cur.execute("SELECT updated_at FROM links WHERE slug = 'touch'")
        after = cur.fetchone()[0]
    assert after > before


def test_deleting_a_link_cascades_clicks(client, database_url):
    client.post(
        "/api/links", json={"target_url": "https://example.com/c", "slug": "cascade"}
    )
    client.get("/s/cascade")
    client.delete("/api/links/cascade")
    with psycopg.connect(database_url) as conn, conn.cursor() as cur:
        cur.execute("SELECT COUNT(*) FROM clicks")
        assert cur.fetchone()[0] == 0


def test_slug_unique_constraint(client, database_url):
    client.post(
        "/api/links", json={"target_url": "https://example.com/u", "slug": "unique"}
    )
    with psycopg.connect(database_url) as conn, conn.cursor() as cur:
        try:
            cur.execute(
                "INSERT INTO links (slug, target_url) VALUES ('unique', 'https://example.com/x')"
            )
        except psycopg.errors.UniqueViolation:
            conn.rollback()
        else:  # pragma: no cover
            raise AssertionError("unique constraint did not fire")
    assert client.get("/api/links/unique").status_code == 200


def test_daily_clicks_view_exists(client, database_url):
    client.post(
        "/api/links", json={"target_url": "https://example.com/v", "slug": "viewed"}
    )
    client.get("/s/viewed")
    with psycopg.connect(database_url) as conn, conn.cursor() as cur:
        cur.execute("SELECT SUM(clicks) FROM daily_clicks")
        assert cur.fetchone()[0] == 1
