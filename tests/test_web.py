"""Server-rendered pages."""
def seed(client):
    client.post(
        "/api/links",
        json={"target_url": "https://example.com/one", "slug": "one", "title": "One"},
    )
    client.post(
        "/api/links",
        json={"target_url": "https://example.com/two", "slug": "two", "title": "Two"},
    )
    client.get("/s/one", headers={"User-Agent": "Mozilla/5.0 (iPhone)"})


def test_dashboard_renders_summary_and_links(client):
    seed(client)
    response = client.get("/")
    html = response.get_data(as_text=True)
    assert response.status_code == 200
    assert "Every link," in html
    assert "one" in html and "two" in html
    assert "data-stat=\"total_clicks\"" in html
    assert "http://testserver/s/one" in html


def test_dashboard_empty_state(client):
    html = client.get("/").get_data(as_text=True)
    assert "No links yet" in html


def test_detail_page_shows_clicks(client):
    seed(client)
    html = client.get("/l/one").get_data(as_text=True)
    assert "click" in html.lower()
    assert "mobile" in html
    assert "One" in html


def test_detail_page_handles_unknown_slug(client):
    assert client.get("/l/ghost").status_code == 404


def test_paused_link_detail_page(client):
    seed(client)
    client.patch("/api/links/one", json={"is_active": False})
    html = client.get("/l/one").get_data(as_text=True)
    assert "paused" in html


def test_error_page_is_branded(client):
    response = client.get("/missing-page")
    assert response.status_code == 404
    html = response.get_data(as_text=True)
    assert "404" in html
    assert "Back to dashboard" in html


def test_robots_txt(client):
    response = client.get("/robots.txt")
    assert response.status_code == 200
    assert "Disallow: /api/" in response.get_data(as_text=True)
