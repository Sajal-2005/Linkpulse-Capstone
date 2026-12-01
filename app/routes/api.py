"""JSON API for link management and analytics."""
from __future__ import annotations

import psycopg
from flask import Blueprint, current_app, jsonify, request

from .. import metrics, repository
from ..db import connection
from ..services import (
    ValidationError,
    generate_slug,
    normalise_slug,
    normalise_title,
    normalise_url,
)

bp = Blueprint("api", __name__, url_prefix="/api")

MAX_PAGE_SIZE = 100


def _settings():
    return current_app.config["SETTINGS"]


def _serialise(link: dict) -> dict:
    base = _settings().base_url
    return {
        "id": link["id"],
        "slug": link["slug"],
        "short_url": f"{base}/s/{link['slug']}",
        "target_url": link["target_url"],
        "title": link["title"],
        "is_active": link["is_active"],
        "click_count": link.get("click_count", 0),
        "last_clicked_at": _iso(link.get("last_clicked_at")),
        "created_at": _iso(link["created_at"]),
        "updated_at": _iso(link["updated_at"]),
    }


def _iso(value):
    return value.isoformat() if value else None


def _pagination() -> tuple[int, int]:
    try:
        limit = int(request.args.get("limit", 50))
        offset = int(request.args.get("offset", 0))
    except ValueError as exc:
        raise ValidationError("limit and offset must be integers.", field="pagination") from exc
    if not 1 <= limit <= MAX_PAGE_SIZE:
        raise ValidationError(f"limit must be between 1 and {MAX_PAGE_SIZE}.", field="limit")
    if offset < 0:
        raise ValidationError("offset must be zero or greater.", field="offset")
    return limit, offset


def _link_or_404(conn, slug: str) -> dict:
    link = repository.get_link(conn, slug)
    if link is None:
        raise LookupError(slug)
    return link


@bp.get("/links")
def list_links():
    limit, offset = _pagination()
    search = (request.args.get("q") or "").strip() or None
    status = (request.args.get("status") or "").strip() or None
    if status not in {None, "", "active", "paused"}:
        raise ValidationError("status must be active or paused.", field="status")
    with connection(current_app) as conn:
        rows, total = repository.list_links(conn, search, status, limit, offset)
    return jsonify(
        {
            "items": [_serialise(row) for row in rows],
            "total": total,
            "limit": limit,
            "offset": offset,
        }
    )


@bp.post("/links")
def create_link():
    payload = request.get_json(silent=True) or {}
    target_url = normalise_url(payload.get("target_url", ""))
    title = normalise_title(payload.get("title"))
    slug = normalise_slug(payload.get("slug"))
    length = _settings().slug_length

    with connection(current_app) as conn:
        if slug:
            if repository.get_link(conn, slug):
                return jsonify({"error": f"Slug '{slug}' is already in use.", "field": "slug"}), 409
        else:
            for _ in range(6):
                candidate = generate_slug(length)
                if not repository.get_link(conn, candidate):
                    slug = candidate
                    break
            else:  # pragma: no cover - astronomically unlikely
                return jsonify({"error": "Could not allocate a unique slug."}), 503
        try:
            link = repository.create_link(conn, slug, target_url, title)
        except psycopg.errors.UniqueViolation:
            conn.rollback()
            return jsonify({"error": f"Slug '{slug}' is already in use.", "field": "slug"}), 409
        summary = repository.overview(conn)

    metrics.LINKS.labels(state="total").set(summary["total_links"])
    metrics.LINKS.labels(state="active").set(summary["active_links"])
    return jsonify({"link": _serialise(link)}), 201


@bp.get("/links/<slug>")
def get_link(slug: str):
    slug = normalise_slug(slug)
    with connection(current_app) as conn:
        link = _link_or_404(conn, slug)
        return jsonify(
            {
                "link": _serialise(link),
                "recent_clicks": [
                    {
                        "clicked_at": _iso(row["clicked_at"]),
                        "referrer": row["referrer"] or "direct",
                        "device": row["device"],
                        "ip_fingerprint": row["ip_fingerprint"],
                    }
                    for row in repository.recent_clicks(conn, slug)
                ],
                "devices": repository.device_breakdown(conn, slug),
            }
        )


@bp.patch("/links/<slug>")
def update_link(slug: str):
    payload = request.get_json(silent=True) or {}
    changes: dict = {}
    if "target_url" in payload:
        changes["target_url"] = normalise_url(payload["target_url"])
    if "title" in payload:
        changes["title"] = normalise_title(payload["title"])
    if "is_active" in payload:
        if not isinstance(payload["is_active"], bool):
            raise ValidationError("is_active must be true or false.", field="is_active")
        changes["is_active"] = payload["is_active"]
    if not changes:
        raise ValidationError("No supported fields supplied.", field="body")

    with connection(current_app) as conn:
        link = repository.update_link(conn, slug, changes)
        if link is None:
            raise LookupError(slug)
        summary = repository.overview(conn)
    metrics.LINKS.labels(state="active").set(summary["active_links"])
    return jsonify({"link": _serialise(link)})


@bp.delete("/links/<slug>")
def delete_link(slug: str):
    with connection(current_app) as conn:
        if not repository.delete_link(conn, slug):
            raise LookupError(slug)
        summary = repository.overview(conn)
    metrics.LINKS.labels(state="total").set(summary["total_links"])
    metrics.LINKS.labels(state="active").set(summary["active_links"])
    return "", 204


@bp.get("/stats")
def stats():
    days = min(max(int(request.args.get("days", 14)), 1), 90)
    with connection(current_app) as conn:
        summary = repository.overview(conn)
        series = repository.clicks_per_day(conn, days)
        top = repository.top_links(conn, 5)
        metrics.LINKS.labels(state="total").set(summary["total_links"])
        metrics.LINKS.labels(state="active").set(summary["active_links"])
        metrics.CLICKS.set(summary["total_clicks"])
    return jsonify(
        {
            "summary": summary,
            "clicks_per_day": series,
            "top_links": [_serialise(row) for row in top],
        }
    )


@bp.errorhandler(ValidationError)
def handle_validation(error: ValidationError):
    return jsonify({"error": error.message, "field": error.field}), 422


@bp.errorhandler(LookupError)
def handle_missing(error: LookupError):
    return jsonify({"error": f"Link '{error.args[0]}' was not found."}), 404
