"""URL validation, slug generation and click enrichment."""
from __future__ import annotations

import hashlib
import ipaddress
import re
import secrets
import string
from urllib.parse import urlparse, urlunparse

SLUG_PATTERN = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_-]{2,31}$")

RESERVED_SLUGS = {
    "api", "s", "l", "health", "metrics", "static", "admin", "app",
    "assets", "login", "logout", "signup", "docs", "favicon.ico",
}

ALPHABET = string.ascii_letters + string.digits
MAX_URL_LENGTH = 2048


class ValidationError(ValueError):
    """Raised when user input cannot be accepted."""

    def __init__(self, message: str, field: str = "target_url"):
        super().__init__(message)
        self.message = message
        self.field = field


def normalise_url(raw: str) -> str:
    """Validate a destination URL and return a canonical form.

    Only absolute http(s) URLs are accepted so a short link can never become a
    javascript: or data: vector.  Fragments are dropped because they are never
    sent to the destination server.
    """
    value = (raw or "").strip()
    if not value:
        raise ValidationError("A destination URL is required.")
    if len(value) > MAX_URL_LENGTH:
        raise ValidationError("Destination URL is longer than 2048 characters.")
    if any(ch.isspace() for ch in value):
        raise ValidationError("Destination URL must not contain whitespace.")

    parsed = urlparse(value)
    if parsed.scheme.lower() not in {"http", "https"}:
        raise ValidationError("Destination URL must start with http:// or https://.")
    if not parsed.netloc or "." not in parsed.netloc:
        raise ValidationError("Destination URL must contain a valid host name.")
    if parsed.username or parsed.password:
        raise ValidationError("Credentials in the destination URL are not allowed.")

    if _is_local_host((parsed.hostname or "").lower()):
        raise ValidationError("Loopback destinations are not allowed in short links.")

    return urlunparse(
        (
            parsed.scheme.lower(),
            parsed.netloc.lower(),
            parsed.path or "/",
            parsed.params,
            parsed.query,
            "",
        )
    )


def _is_local_host(hostname: str) -> bool:
    """Reject names and addresses that only resolve inside the host machine."""
    if hostname in {"localhost", "localhost.localdomain"} or hostname.endswith(".localhost"):
        return True
    try:
        address = ipaddress.ip_address(hostname)
    except ValueError:
        return False
    return address.is_loopback or address.is_unspecified or address.is_link_local


def normalise_slug(raw: str | None) -> str | None:
    if raw is None or not str(raw).strip():
        return None
    slug = str(raw).strip()
    if slug.lower() in RESERVED_SLUGS:
        raise ValidationError(f"'{slug}' is a reserved slug.", field="slug")
    if not SLUG_PATTERN.match(slug):
        raise ValidationError(
            "Slug must be 3-32 characters and use letters, numbers, hyphen or underscore.",
            field="slug",
        )
    return slug


def generate_slug(length: int = 7) -> str:
    return "".join(secrets.choice(ALPHABET) for _ in range(length))


def normalise_title(raw: str | None) -> str | None:
    if raw is None:
        return None
    title = str(raw).strip()
    if not title:
        return None
    if len(title) > 120:
        raise ValidationError("Title must be 120 characters or fewer.", field="title")
    return title


def classify_device(user_agent: str | None) -> str:
    agent = (user_agent or "").lower()
    if not agent:
        return "unknown"
    if any(token in agent for token in ("bot", "crawler", "spider", "curl", "wget", "python-requests")):
        return "automation"
    if "ipad" in agent or "tablet" in agent:
        return "tablet"
    if "mobi" in agent or "iphone" in agent or "android" in agent:
        return "mobile"
    return "desktop"


def hash_ip(ip: str | None, salt: str) -> str:
    """Store a salted, truncated SHA-256 fingerprint rather than a raw address."""
    value = f"{salt}:{ip or 'unknown'}".encode()
    return hashlib.sha256(value).hexdigest()[:32]
