"""Liveness, readiness and build metadata endpoints."""
from __future__ import annotations

import time

import psycopg
from flask import Blueprint, current_app, jsonify

from .. import metrics
from ..db import connection

bp = Blueprint("health", __name__)

STARTED_AT = time.time()


@bp.get("/health/live")
def live():
    """Process-level probe: no database dependency."""
    settings = current_app.config["SETTINGS"]
    return jsonify(
        {
            "status": "live",
            "version": settings.app_version,
            "uptime_seconds": round(time.time() - STARTED_AT, 1),
        }
    )


@bp.get("/health/ready")
def ready():
    """Traffic readiness: database reachable and schema present."""
    checks = {"database": False, "schema": False}
    try:
        with connection(current_app) as conn, conn.cursor() as cur:
            cur.execute("SELECT 1 AS ok")
            checks["database"] = cur.fetchone()["ok"] == 1
            cur.execute("SELECT to_regclass('public.links') IS NOT NULL AS present")
            checks["schema"] = bool(cur.fetchone()["present"])
        metrics.DB_UP.set(1)
    except psycopg.Error:
        metrics.DB_UP.set(0)
        current_app.logger.exception("readiness check failed")
        return jsonify({"status": "not-ready", "checks": checks}), 503

    healthy = all(checks.values())
    if not healthy:
        return jsonify({"status": "not-ready", "checks": checks}), 503
    return jsonify({"status": "ready", "checks": checks})


@bp.get("/api/version")
def version():
    settings = current_app.config["SETTINGS"]
    return jsonify(
        {
            "application": "linkpulse",
            "version": settings.app_version,
            "git_sha": settings.git_sha,
            "build_date": settings.build_date,
            "uptime_seconds": round(time.time() - STARTED_AT, 1),
        }
    )
