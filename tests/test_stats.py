"""Aggregate analytics endpoints."""
def make(client, slug, target="https://example.com/x"):
    return client.post("/api/links", json={"target_url": target, "slug": slug})


def test_stats_shape_on_empty_database(client):
    body = client.get("/api/stats").get_json()
    assert body["summary"]["total_links"] == 0
    assert body["summary"]["total_clicks"] == 0
    assert len(body["clicks_per_day"]) == 14
    assert all(point["clicks"] == 0 for point in body["clicks_per_day"])


def test_stats_counts_links_and_clicks(client):
    make(client, "one")
    make(client, "two")
    client.patch("/api/links/two", json={"is_active": False})
    for _ in range(4):
        client.get("/s/one")

    body = client.get("/api/stats").get_json()
    summary = body["summary"]
    assert summary["total_links"] == 2
    assert summary["active_links"] == 1
    assert summary["total_clicks"] == 4
    assert summary["clicked_links"] == 1
    assert summary["clicks_24h"] == 4
    assert summary["average_clicks_per_link"] == 2.0


def test_stats_timeseries_covers_requested_window(client):
    make(client, "series")
    body = client.get("/api/stats?days=7").get_json()
    assert len(body["clicks_per_day"]) == 7
    days = [point["day"] for point in body["clicks_per_day"]]
    assert days == sorted(days)
    assert body["clicks_per_day"][-1]["clicks"] == 0


def test_stats_days_is_clamped(client):
    assert len(client.get("/api/stats?days=1000").get_json()["clicks_per_day"]) == 90
    assert len(client.get("/api/stats?days=0").get_json()["clicks_per_day"]) == 1


def test_top_links_order(client):
    make(client, "quiet")
    make(client, "loud")
    for _ in range(5):
        client.get("/s/loud")
    top = client.get("/api/stats").get_json()["top_links"]
    assert top[0]["slug"] == "loud"
    assert top[0]["click_count"] == 5
    assert len(top) <= 5
