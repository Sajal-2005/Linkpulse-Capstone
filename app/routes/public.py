"""Server-rendered dashboard, detail page and the redirect hot path."""
from __future__ import annotations

import logging

import psycopg
from flask import Blueprint, abort, current_app, redirect, render_template, request

from .. import repository
from ..db import connection
from ..logging_conf import client_ip
from ..services import classify_device, hash_ip

bp = Blueprint("public", __name__)
log = logging.getLogger("linkpulse.redirect")


@bp.get("/")
def dashboard():
    settings = current_app.config["SETTINGS"]
    with connection(current_app) as conn:
        summary = repository.overview(conn)
        series = repository.clicks_per_day(conn, 14)
        links, total = repository.list_links(conn, limit=50)
    return render_template(
        "index.html",
        summary=summary,
        series=series,
        links=links,
        total=total,
        base_url=settings.base_url,
    )


@bp.get("/l/<slug>")
def link_detail(slug: str):
    settings = current_app.config["SETTINGS"]
    with connection(current_app) as conn:
        link = repository.get_link(conn, slug)
        if link is None:
            abort(404)
        clicks = repository.recent_clicks(conn, slug, limit=12)
        devices = repository.device_breakdown(conn, slug)
    return render_template(
        "detail.html",
        link=link,
        clicks=clicks,
        devices=devices,
        base_url=settings.base_url,
    )


@bp.get("/s/<slug>")
def follow(slug: str):
    """Resolve a short slug. 302 keeps the mapping revisable and trackable."""
    settings = current_app.config["SETTINGS"]
    with connection(current_app) as conn:
        link = repository.get_link(conn, slug)
        if link is None:
            abort(404)
        if not link["is_active"]:
            return render_template(
                "error.html",
                code=410,
                message="This link has been paused by its owner.",
            ), 410
        try:
            repository.record_click(
                conn,
                link["id"],
                referrer=request.headers.get("Referer"),
                user_agent=request.headers.get("User-Agent"),
                device=classify_device(request.headers.get("User-Agent")),
                ip_hash=hash_ip(client_ip(request), settings.ip_hash_salt),
            )
        except psycopg.Error:  # analytics must never break navigation
            conn.rollback()
            log.exception("click write failed slug=%s", slug)
    return redirect(link["target_url"], code=302)


@bp.get("/robots.txt")
def robots():
    return "User-agent: *\nDisallow: /api/\nDisallow: /l/\n", 200, {"Content-Type": "text/plain"}
