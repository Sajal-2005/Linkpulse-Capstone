"""Probe endpoints, headers and the Prometheus scrape."""
def test_liveness_has_no_dependency(client):
    response = client.get("/health/live")
    body = response.get_json()
    assert response.status_code == 200
    assert body["status"] == "live"
    assert body["version"] == "1.0.0"
    assert body["uptime_seconds"] >= 0


def test_readiness_reports_database_and_schema(client):
    response = client.get("/health/ready")
    body = response.get_json()
    assert response.status_code == 200
    assert body == {"status": "ready", "checks": {"database": True, "schema": True}}


def test_version_endpoint_exposes_build_metadata(client):
    body = client.get("/api/version").get_json()
    assert body["application"] == "linkpulse"
    assert body["version"] == "1.0.0"
    assert body["git_sha"] == "test-sha"
    assert body["build_date"] == "2026-12-01T00:00:00Z"


def test_metrics_exposes_named_series(client):
    client.get("/health/live")
    response = client.get("/metrics")
    text = response.get_data(as_text=True)
    assert response.status_code == 200
    assert "linkpulse_http_requests_total" in text
    assert "linkpulse_http_request_duration_seconds_bucket" in text
    assert "linkpulse_database_up 1.0" in text
    assert 'linkpulse_build_info{git_sha="test-sha",version="1.0.0"} 1.0' in text


def test_security_headers_on_responses(client):
    response = client.get("/health/live")
    assert response.headers["X-Content-Type-Options"] == "nosniff"
    assert response.headers["X-Frame-Options"] == "DENY"
    assert len(response.headers["X-Request-ID"]) == 12


def test_request_id_is_echoed(client):
    response = client.get("/health/live", headers={"X-Request-ID": "trace-0001"})
    assert response.headers["X-Request-ID"] == "trace-0001"


def test_unknown_api_path_returns_json_404(client):
    response = client.get("/api/nope")
    assert response.status_code == 404
    assert response.is_json
    assert response.get_json()["status"] == 404
