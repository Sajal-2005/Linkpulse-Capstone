"""SQL repository for links and clicks.

All statements are parameterised.  The module is deliberately thin: route
handlers decide HTTP semantics, this module owns persistence.
"""
from __future__ import annotations

import psycopg

LINK_COLUMNS = """
    l.id, l.slug, l.target_url, l.title, l.is_active,
    l.created_at, l.updated_at,
    COALESCE(c.click_count, 0)::int AS click_count,
    c.last_clicked_at
"""

LIST_SQL = f"""
    SELECT {LINK_COLUMNS}
    FROM links l
    LEFT JOIN (
        SELECT link_id, COUNT(*) AS click_count, MAX(clicked_at) AS last_clicked_at
        FROM clicks GROUP BY link_id
    ) c ON c.link_id = l.id
"""


def create_link(
    conn: psycopg.Connection,
    slug: str,
    target_url: str,
    title: str | None,
) -> dict:
    with conn.cursor() as cur:
        cur.execute(
            """
            INSERT INTO links (slug, target_url, title)
            VALUES (%s, %s, %s)
            RETURNING id, slug, target_url, title, is_active, created_at, updated_at
            """,
            (slug, target_url, title),
        )
        row = cur.fetchone()
    conn.commit()
    row["click_count"] = 0
    row["last_clicked_at"] = None
    return row


def get_link(conn: psycopg.Connection, slug: str) -> dict | None:
    with conn.cursor() as cur:
        cur.execute(LIST_SQL + " WHERE l.slug = %s", (slug,))
        return cur.fetchone()


def get_link_by_id(conn: psycopg.Connection, link_id: int) -> dict | None:
    with conn.cursor() as cur:
        cur.execute(LIST_SQL + " WHERE l.id = %s", (link_id,))
        return cur.fetchone()


def list_links(
    conn: psycopg.Connection,
    search: str | None = None,
    status: str | None = None,
    limit: int = 50,
    offset: int = 0,
) -> tuple[list[dict], int]:
    where: list[str] = []
    params: list[object] = []
    if search:
        where.append("(l.slug ILIKE %s OR l.target_url ILIKE %s OR COALESCE(l.title, '') ILIKE %s)")
        like = f"%{search}%"
        params.extend([like, like, like])
    if status == "active":
        where.append("l.is_active IS TRUE")
    elif status == "paused":
        where.append("l.is_active IS FALSE")
    clause = f" WHERE {' AND '.join(where)}" if where else ""

    with conn.cursor() as cur:
        # Columns and operators are fixed; only the WHERE clause shape varies and
        # every user value remains a bound parameter.
        cur.execute("SELECT COUNT(*) AS total FROM links l" + clause, params)  # nosec B608
        total = int(cur.fetchone()["total"])
        cur.execute(
            LIST_SQL + clause + " ORDER BY l.created_at DESC, l.id DESC LIMIT %s OFFSET %s",
            [*params, limit, offset],
        )
        rows = cur.fetchall()
    return rows, total


def update_link(conn: psycopg.Connection, slug: str, changes: dict) -> dict | None:
    allowed = {k: v for k, v in changes.items() if k in {"title", "target_url", "is_active"}}
    if not allowed:
        return get_link(conn, slug)
    assignments = ", ".join(f"{column} = %s" for column in allowed)
    values = [*allowed.values(), slug]
    with conn.cursor() as cur:
        # `assignments` is built from the allow-list above, never from user text.
        cur.execute(
            f"UPDATE links SET {assignments}, updated_at = now() WHERE slug = %s",  # nosec B608
            values,
        )
        if cur.rowcount == 0:
            conn.commit()
            return None
    conn.commit()
    return get_link(conn, slug)


def delete_link(conn: psycopg.Connection, slug: str) -> bool:
    with conn.cursor() as cur:
        cur.execute("DELETE FROM links WHERE slug = %s", (slug,))
        deleted = cur.rowcount > 0
    conn.commit()
    return deleted


def record_click(
    conn: psycopg.Connection,
    link_id: int,
    referrer: str | None,
    user_agent: str | None,
    device: str,
    ip_hash: str,
) -> None:
    with conn.cursor() as cur:
        cur.execute(
            """
            INSERT INTO clicks (link_id, referrer, user_agent, device, ip_hash)
            VALUES (%s, %s, %s, %s, %s)
            """,
            (link_id, (referrer or "")[:512], (user_agent or "")[:512], device, ip_hash),
        )
    conn.commit()


def overview(conn: psycopg.Connection) -> dict:
    with conn.cursor() as cur:
        cur.execute(
            """
            SELECT
                (SELECT COUNT(*) FROM links)::int                    AS total_links,
                (SELECT COUNT(*) FROM links WHERE is_active)::int    AS active_links,
                (SELECT COUNT(*) FROM clicks)::int                   AS total_clicks,
                (SELECT COUNT(DISTINCT link_id) FROM clicks)::int    AS clicked_links,
                (SELECT COUNT(*) FROM clicks
                  WHERE clicked_at >= now() - interval '24 hours')::int AS clicks_24h
            """
        )
        summary = cur.fetchone()
        cur.execute(
            """
            SELECT COALESCE(
                (SELECT COUNT(*) FROM clicks)::float
                / GREATEST((SELECT COUNT(*) FROM links), 1), 0
            )::float AS average
            """
        )
        summary["average_clicks_per_link"] = round(float(cur.fetchone()["average"]), 2)
    return summary


def top_links(conn: psycopg.Connection, limit: int = 5) -> list[dict]:
    with conn.cursor() as cur:
        cur.execute(
            LIST_SQL + " ORDER BY click_count DESC, l.created_at DESC LIMIT %s",
            (limit,),
        )
        return cur.fetchall()


def clicks_per_day(conn: psycopg.Connection, days: int = 14) -> list[dict]:
    with conn.cursor() as cur:
        cur.execute(
            """
            SELECT to_char(day, 'YYYY-MM-DD') AS day,
                   COALESCE(COUNT(c.id), 0)::int AS clicks
            FROM generate_series(
                     current_date - (%s::int - 1), current_date, interval '1 day'
                 ) AS day
            LEFT JOIN clicks c
                   ON c.clicked_at >= day AND c.clicked_at < day + interval '1 day'
            GROUP BY day ORDER BY day
            """,
            (days,),
        )
        return cur.fetchall()


def recent_clicks(conn: psycopg.Connection, slug: str, limit: int = 20) -> list[dict]:
    with conn.cursor() as cur:
        cur.execute(
            """
            SELECT c.clicked_at, c.referrer, c.device, left(c.ip_hash, 8) AS ip_fingerprint
            FROM clicks c JOIN links l ON l.id = c.link_id
            WHERE l.slug = %s
            ORDER BY c.clicked_at DESC LIMIT %s
            """,
            (slug, limit),
        )
        return cur.fetchall()


def device_breakdown(conn: psycopg.Connection, slug: str) -> list[dict]:
    with conn.cursor() as cur:
        cur.execute(
            """
            SELECT c.device, COUNT(*)::int AS clicks
            FROM clicks c JOIN links l ON l.id = c.link_id
            WHERE l.slug = %s GROUP BY c.device ORDER BY clicks DESC
            """,
            (slug,),
        )
        return cur.fetchall()
