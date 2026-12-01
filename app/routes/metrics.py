"""The metrics scrape target kept separate from business routes."""
from __future__ import annotations

import psycopg
from flask import Blueprint, Response, current_app
from prometheus_client import CONTENT_TYPE_LATEST, generate_latest

from .. import metrics, repository
from ..db import connection

bp = Blueprint("metrics", __name__)


@bp.get("/metrics")
def scrape():
    try:
        with connection(current_app) as conn:
            summary = repository.overview(conn)
        metrics.LINKS.labels(state="total").set(summary["total_links"])
        metrics.LINKS.labels(state="active").set(summary["active_links"])
        metrics.CLICKS.set(summary["total_clicks"])
        metrics.DB_UP.set(1)
    except psycopg.Error:  # scrape must still return the process metrics
        metrics.DB_UP.set(0)
        current_app.logger.warning("metrics refresh skipped: database unavailable")
    return Response(generate_latest(), mimetype=CONTENT_TYPE_LATEST)
