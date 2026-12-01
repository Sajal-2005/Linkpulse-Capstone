"""Prometheus instrumentation shared by the HTTP layer."""
from __future__ import annotations

from prometheus_client import Counter, Gauge, Histogram

REQUESTS = Counter(
    "linkpulse_http_requests_total",
    "HTTP requests processed by the application.",
    ["method", "endpoint", "status"],
)

LATENCY = Histogram(
    "linkpulse_http_request_duration_seconds",
    "Wall-clock duration of HTTP requests.",
    ["method", "endpoint"],
    buckets=(0.005, 0.01, 0.025, 0.05, 0.1, 0.25, 0.5, 1.0, 2.5, 5.0),
)

INFLIGHT = Gauge(
    "linkpulse_http_requests_in_flight",
    "Requests currently being served.",
)

LINKS = Gauge("linkpulse_links", "Stored links by state.", ["state"])
CLICKS = Gauge("linkpulse_clicks", "Total recorded clicks.")
DB_UP = Gauge("linkpulse_database_up", "1 when the database answered the readiness probe.")
BUILD_INFO = Gauge(
    "linkpulse_build_info",
    "Build metadata of the running image.",
    ["version", "git_sha"],
)


def record_request(method: str, endpoint: str, status: int, seconds: float) -> None:
    REQUESTS.labels(method=method, endpoint=endpoint, status=str(status)).inc()
    LATENCY.labels(method=method, endpoint=endpoint).observe(seconds)
