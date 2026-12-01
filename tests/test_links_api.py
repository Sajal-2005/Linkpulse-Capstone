"""CRUD behaviour of the JSON API."""
import pytest


def create(client, **payload):
    body = {"target_url": "https://example.com/target", **payload}
    return client.post("/api/links", json=body)


def test_create_link_returns_201_and_short_url(client):
    response = create(client, title="Docs")
    assert response.status_code == 201
    link = response.get_json()["link"]
    assert link["slug"]
    assert link["short_url"] == f"http://testserver/s/{link['slug']}"
    assert link["target_url"] == "https://example.com/target"
    assert link["title"] == "Docs"
    assert link["is_active"] is True
    assert link["click_count"] == 0


def test_create_link_with_custom_slug(client):
    response = create(client, slug="capstone-demo")
    assert response.status_code == 201
    assert response.get_json()["link"]["slug"] == "capstone-demo"


def test_duplicate_slug_returns_409(client):
    create(client, slug="taken")
    response = create(client, slug="taken")
    assert response.status_code == 409
    assert response.get_json()["field"] == "slug"


def test_invalid_url_returns_422(client):
    response = client.post("/api/links", json={"target_url": "javascript:alert(1)"})
    assert response.status_code == 422
    assert response.get_json()["field"] == "target_url"


def test_reserved_slug_is_rejected(client):
    response = create(client, slug="api")
    assert response.status_code == 422
    assert "reserved" in response.get_json()["error"]


def test_overlong_title_is_rejected(client):
    response = create(client, title="x" * 130)
    assert response.status_code == 422
    assert response.get_json()["field"] == "title"


def test_missing_body_is_treated_as_invalid(client):
    response = client.post("/api/links")
    assert response.status_code == 422


def test_list_links_is_paginated(client):
    for index in range(5):
        create(client, slug=f"link-{index}")
    response = client.get("/api/links?limit=2&offset=2")
    assert response.status_code == 200
    body = response.get_json()
    assert body["total"] == 5
    assert len(body["items"]) == 2
    assert body["limit"] == 2
    assert body["offset"] == 2


@pytest.mark.parametrize("query", ["limit=0", "limit=101", "offset=-1", "limit=abc"])
def test_invalid_pagination_is_rejected(client, query):
    assert client.get(f"/api/links?{query}").status_code == 422


def test_search_matches_slug_title_and_url(client):
    create(client, slug="alpha", title="Newsletter")
    create(client, slug="beta", target_url="https://example.org/special")
    assert client.get("/api/links?q=alpha").get_json()["total"] == 1
    assert client.get("/api/links?q=newsletter").get_json()["total"] == 1
    assert client.get("/api/links?q=special").get_json()["total"] == 1


def test_status_filter(client):
    create(client, slug="on-link")
    paused = create(client, slug="off-link").get_json()["link"]
    client.patch(f"/api/links/{paused['slug']}", json={"is_active": False})
    assert client.get("/api/links?status=active").get_json()["total"] == 1
    assert client.get("/api/links?status=paused").get_json()["total"] == 1
    assert client.get("/api/links?status=weird").status_code == 422


def test_get_single_link(client):
    slug = create(client, slug="single").get_json()["link"]["slug"]
    body = client.get(f"/api/links/{slug}").get_json()
    assert body["link"]["slug"] == "single"
    assert body["recent_clicks"] == []
    assert body["devices"] == []


def test_get_unknown_link_returns_404(client):
    response = client.get("/api/links/missing")
    assert response.status_code == 404
    assert "not found" in response.get_json()["error"]


def test_patch_updates_state_and_title(client):
    create(client, slug="mutable", title="Old")
    response = client.patch(
        "/api/links/mutable", json={"title": "New", "is_active": False}
    )
    assert response.status_code == 200
    link = response.get_json()["link"]
    assert link["title"] == "New"
    assert link["is_active"] is False


def test_patch_retargets_url(client):
    create(client, slug="retarget")
    response = client.patch(
        "/api/links/retarget", json={"target_url": "https://example.net/moved"}
    )
    assert response.get_json()["link"]["target_url"] == "https://example.net/moved"


def test_patch_rejects_invalid_payloads(client):
    create(client, slug="strict")
    assert client.patch("/api/links/strict", json={}).status_code == 422
    assert client.patch("/api/links/strict", json={"is_active": "yes"}).status_code == 422
    assert (
        client.patch(
            "/api/links/strict", json={"target_url": "file:///etc/passwd"}
        ).status_code
        == 422
    )
    assert client.patch("/api/links/unknown", json={"title": "x"}).status_code == 404


def test_delete_removes_link(client):
    create(client, slug="temporary")
    assert client.delete("/api/links/temporary").status_code == 204
    assert client.get("/api/links/temporary").status_code == 404
    assert client.delete("/api/links/temporary").status_code == 404


def test_method_not_allowed_returns_json(client):
    response = client.put("/api/links")
    assert response.status_code == 405
    assert response.get_json()["status"] == 405
