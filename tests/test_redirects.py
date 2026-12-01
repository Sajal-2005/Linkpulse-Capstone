"""Redirect hot path and click capture."""
import psycopg
from psycopg.rows import dict_row

AGENT_DESKTOP = "Mozilla/5.0 (X11; Linux x86_64) Chrome/131"


def make_link(client, slug="goto", target="https://example.com/landing"):
    response = client.post(
        "/api/links", json={"target_url": target, "slug": slug, "title": "Go"}
    )
    assert response.status_code == 201
    return response.get_json()["link"]


def count_clicks(database_url, slug):
    with psycopg.connect(database_url) as conn, conn.cursor() as cur:
        cur.execute(
            "SELECT COUNT(*) FROM clicks c JOIN links l ON l.id = c.link_id WHERE l.slug = %s",
            (slug,),
        )
        return cur.fetchone()[0]


def test_redirect_returns_302_to_destination(client):
    make_link(client)
    response = client.get("/s/goto")
    assert response.status_code == 302
    assert response.headers["Location"] == "https://example.com/landing"


def test_redirect_records_click(client, database_url):
    make_link(client)
    client.get("/s/goto", headers={"User-Agent": AGENT_DESKTOP, "Referer": "https://news.example/"})
    assert count_clicks(database_url, "goto") == 1

    with psycopg.connect(database_url, row_factory=dict_row) as conn, conn.cursor() as cur:
        cur.execute("SELECT referrer, device, length(ip_hash) AS fp FROM clicks")
        row = cur.fetchone()
    assert row["referrer"] == "https://news.example/"
    assert row["device"] == "desktop"
    assert row["fp"] == 32


def test_mobile_and_automation_devices_are_recorded(client, database_url):
    make_link(client, slug="multi")
    client.get("/s/multi", headers={"User-Agent": "Mozilla/5.0 (iPhone; CPU iPhone OS 18_0)"})
    client.get("/s/multi", headers={"User-Agent": "curl/8.4.0"})
    with psycopg.connect(database_url) as conn, conn.cursor() as cur:
        cur.execute("SELECT device FROM clicks ORDER BY id")
        devices = [row[0] for row in cur.fetchall()]
    assert devices == ["mobile", "automation"]


def test_paused_link_returns_410_and_does_not_record(client, database_url):
    make_link(client)
    client.patch("/api/links/goto", json={"is_active": False})
    response = client.get("/s/goto")
    assert response.status_code == 410
    assert count_clicks(database_url, "goto") == 0


def test_unknown_slug_returns_404(client):
    assert client.get("/s/does-not-exist").status_code == 404


def test_click_count_appears_in_api(client):
    make_link(client)
    for _ in range(3):
        client.get("/s/goto")
    body = client.get("/api/links/goto").get_json()
    assert body["link"]["click_count"] == 3
    assert body["link"]["last_clicked_at"] is not None
    assert sum(item["clicks"] for item in body["devices"]) == 3


def test_redirect_uses_temporary_status(client):
    make_link(client)
    response = client.get("/s/goto")
    assert response.status_code == 302
    assert response.status_code != 301
