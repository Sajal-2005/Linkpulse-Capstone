"""Flask application factory for LinkPulse."""
from __future__ import annotations

import logging
import time
import uuid

from flask import Flask, g, jsonify, render_template, request

from . import metrics, repository
from .config import Settings
from .db import init_app as init_db
from .logging_conf import client_ip, configure_logging

log = logging.getLogger("linkpulse.app")


def create_app(settings: Settings | None = None) -> Flask:
    settings = settings or Settings.from_env()
    configure_logging(settings.log_level, settings.log_format)

    app = Flask(__name__, static_folder="static", template_folder="templates")
    app.config.update(
        SETTINGS=settings,
        JSON_SORT_KEYS=False,
        MAX_CONTENT_LENGTH=64 * 1024,
    )

    from .routes.api import bp as api_bp
    from .routes.health import bp as health_bp
    from .routes.metrics import bp as metrics_bp
    from .routes.public import bp as public_bp

    app.register_blueprint(public_bp)
    app.register_blueprint(health_bp)
    app.register_blueprint(api_bp)
    app.register_blueprint(metrics_bp)

    init_db(app, settings)
    metrics.BUILD_INFO.labels(version=settings.app_version, git_sha=settings.git_sha).set(1)

    _register_request_hooks(app)
    _register_error_handlers(app)
    _register_cli(app)

    log.info(
        "application ready version=%s git_sha=%s base_url=%s",
        settings.app_version,
        settings.git_sha,
        settings.base_url,
        extra={"event": "startup"},
    )
    return app


def _register_request_hooks(app: Flask) -> None:
    @app.before_request
    def begin_request() -> None:
        g.request_id = request.headers.get("X-Request-ID") or uuid.uuid4().hex[:12]
        g.started_at = time.perf_counter()
        metrics.INFLIGHT.inc()

    @app.after_request
    def finish_request(response):
        metrics.INFLIGHT.dec()
        elapsed = time.perf_counter() - getattr(g, "started_at", time.perf_counter())
        endpoint = request.endpoint or "unmatched"
        metrics.record_request(request.method, endpoint, response.status_code, elapsed)
        response.headers["X-Request-ID"] = getattr(g, "request_id", "-")
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
        response.headers["X-Frame-Options"] = "DENY"

        log.info(
            "request method=%s path=%s status=%s duration_ms=%s",
            request.method,
            request.path,
            response.status_code,
            round(elapsed * 1000, 1),
            extra={
                "log_type": "access",
                "request_id": getattr(g, "request_id", None),
                "method": request.method,
                "path": request.path,
                "status": response.status_code,
                "duration_ms": round(elapsed * 1000, 1),
                "remote": client_ip(request),
                "endpoint": endpoint,
            },
        )
        return response


def _wants_json() -> bool:
    return request.path.startswith("/api/") or request.path in {"/health/live", "/health/ready"}


def _register_error_handlers(app: Flask) -> None:
    @app.errorhandler(404)
    def not_found(_error):
        if _wants_json():
            return jsonify({"error": "Not found", "status": 404}), 404
        return render_template("error.html", code=404, message="We could not find that page."), 404

    @app.errorhandler(405)
    def method_not_allowed(_error):
        if _wants_json():
            return jsonify({"error": "Method not allowed", "status": 405}), 405
        return render_template(
            "error.html", code=405, message="That method is not supported here."
        ), 405

    @app.errorhandler(500)
    def server_error(error):
        log.exception("unhandled error", exc_info=error)
        if _wants_json():
            return jsonify({"error": "Internal server error", "status": 500}), 500
        return render_template(
            "error.html", code=500, message="Something went wrong on our side."
        ), 500


def _register_cli(app: Flask) -> None:
    @app.cli.command("refresh-gauges")
    def refresh_gauges() -> None:
        """Publish link and click counters (used by the metrics scrape)."""
        with app.extensions["db_pool"].connection() as conn:
            summary = repository.overview(conn)
        metrics.LINKS.labels(state="total").set(summary["total_links"])
        metrics.LINKS.labels(state="active").set(summary["active_links"])
        metrics.CLICKS.set(summary["total_clicks"])
        print(
            f"links={summary['total_links']} active={summary['active_links']} "
            f"clicks={summary['total_clicks']}"
        )

