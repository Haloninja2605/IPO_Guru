from pathlib import Path

import click
from flask import Flask, jsonify
from werkzeug.middleware.proxy_fix import ProxyFix
from werkzeug.exceptions import RequestEntityTooLarge

from config import Config
from app.extensions import cors, db, init_redis, jwt, limiter


def create_app(test_config=None):
    app = Flask(__name__, instance_relative_config=True)
    app.config.from_object(Config)
    if isinstance(test_config, dict):
        app.config.update(test_config)
    elif test_config is not None:
        app.config.from_object(test_config)

    Path(app.instance_path).mkdir(parents=True, exist_ok=True)
    upload_folder = app.config.get("UPLOAD_FOLDER") or str(
        Path(app.instance_path) / "uploads"
    )
    app.config["UPLOAD_FOLDER"] = str(Path(upload_folder).resolve())
    app.config["EXPORTS_FOLDER"] = str(
        Path(app.config["EXPORTS_FOLDER"]).resolve()
    )

    if app.config["TRUST_PROXY"]:
        app.wsgi_app = ProxyFix(
            app.wsgi_app, x_for=1, x_proto=1, x_host=1
        )

    db.init_app(app)
    jwt.init_app(app)
    cors.init_app(
        app,
        resources={
            r"/api/*": {
                "origins": [
                    origin.strip()
                    for origin in app.config["CORS_ORIGINS"].split(",")
                    if origin.strip()
                ]
            }
        },
    )
    app.extensions["redis"] = init_redis(app)
    limiter.init_app(app)

    from app.tasks.celery_app import init_celery

    init_celery(app)

    from app import models
    from app.api.analysis import analysis_bp
    from app.api.auth import auth_bp
    from app.api.reports import reports_bp
    from app.api.rhp import rhp_bp

    app.register_blueprint(auth_bp, url_prefix="/api/auth")
    app.register_blueprint(rhp_bp, url_prefix="/api")
    app.register_blueprint(analysis_bp, url_prefix="/api/analysis")
    app.register_blueprint(reports_bp, url_prefix="/api/reports")

    @jwt.token_in_blocklist_loader
    def is_token_revoked(_jwt_header, jwt_payload):
        return app.extensions["redis"].exists(
            f"jwt:blocklist:{jwt_payload['jti']}"
        ) > 0

    @app.after_request
    def add_security_headers(response):
        response.headers.setdefault("X-Content-Type-Options", "nosniff")
        response.headers.setdefault("X-Frame-Options", "DENY")
        response.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
        response.headers.setdefault(
            "Permissions-Policy",
            "camera=(), microphone=(), geolocation=()",
        )
        return response

    @app.get("/api/health")
    @limiter.exempt
    def health():
        checks = {"database": "ok", "redis": "ok"}
        try:
            db.session.execute(db.select(1))
        except Exception:
            app.logger.exception("Database health check failed")
            checks["database"] = "unavailable"

        try:
            app.extensions["redis"].ping()
        except Exception:
            app.logger.exception("Redis health check failed")
            checks["redis"] = "unavailable"

        healthy = all(status == "ok" for status in checks.values())
        return jsonify(status="ok" if healthy else "unavailable", checks=checks), (
            200 if healthy else 503
        )

    @app.errorhandler(429)
    def handle_rate_limit(_error):
        return jsonify(error="Too many requests. Please try again later."), 429

    @app.errorhandler(RequestEntityTooLarge)
    def handle_upload_too_large(_error):
        return jsonify(error="RHP PDF exceeds the 60 MB upload limit."), 413

    @app.cli.command("init-db")
    def init_db():
        """Create the database tables for a new local installation."""
        db.create_all()
        click.echo("Database tables created.")

    return app


__all__ = ["create_app", "db", "jwt", "limiter"]
