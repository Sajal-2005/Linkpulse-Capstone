"""Validation and enrichment helpers."""
import pytest

from app.services import (
    ValidationError,
    classify_device,
    generate_slug,
    hash_ip,
    normalise_slug,
    normalise_title,
    normalise_url,
)


@pytest.mark.parametrize(
    "raw, expected",
    [
        ("https://example.com", "https://example.com/"),
        ("  https://Example.COM/Path?q=1#frag ", "https://example.com/Path?q=1"),
        ("http://example.com/a/b", "http://example.com/a/b"),
        ("HTTPS://example.com:8443/x", "https://example.com:8443/x"),
    ],
)
def test_normalise_url_accepts_http_and_https(raw, expected):
    assert normalise_url(raw) == expected


@pytest.mark.parametrize(
    "raw",
    [
        "",
        "example.com",
        "ftp://example.com/file",
        "javascript:alert(1)",
        "data:text/html,hello",
        "https://",
        "https://localhost/secret",
        "https://127.0.0.1/secret",
        "https://user:pass@example.com/",
        "https://example.com/has space",
    ],
)
def test_normalise_url_rejects_invalid_destinations(raw):
    with pytest.raises(ValidationError):
        normalise_url(raw)


def test_normalise_url_rejects_overlong_value():
    with pytest.raises(ValidationError):
        normalise_url("https://example.com/" + "a" * 2100)


def test_slug_rules():
    assert normalise_slug("launch-notes") == "launch-notes"
    assert normalise_slug("abc_123") == "abc_123"
    assert normalise_slug("   ") is None
    assert normalise_slug(None) is None
    for bad in ("ab", "with space", "api", "-leading", "x" * 33):
        with pytest.raises(ValidationError):
            normalise_slug(bad)


def test_generated_slugs_are_unique_enough():
    slugs = {generate_slug(7) for _ in range(200)}
    assert len(slugs) == 200
    assert all(len(slug) == 7 for slug in slugs)


def test_title_normalisation():
    assert normalise_title("  Launch notes ") == "Launch notes"
    assert normalise_title("   ") is None
    assert normalise_title(None) is None
    with pytest.raises(ValidationError):
        normalise_title("x" * 121)


@pytest.mark.parametrize(
    "agent, expected",
    [
        ("Mozilla/5.0 (iPhone; CPU iPhone OS 18_0)", "mobile"),
        ("Mozilla/5.0 (iPad; CPU OS 18_0)", "tablet"),
        ("Mozilla/5.0 (X11; Linux x86_64)", "desktop"),
        ("curl/8.4.0", "automation"),
        ("Googlebot/2.1", "automation"),
        ("", "unknown"),
        (None, "unknown"),
    ],
)
def test_device_classification(agent, expected):
    assert classify_device(agent) == expected


def test_ip_hash_is_salted_and_stable():
    first = hash_ip("203.0.113.9", "salt-a")
    assert first == hash_ip("203.0.113.9", "salt-a")
    assert first != hash_ip("203.0.113.9", "salt-b")
    assert len(first) == 32
    assert "203.0.113.9" not in first
