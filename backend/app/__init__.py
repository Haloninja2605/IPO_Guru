import os
from pathlib import Path

import click
from flask import Flask, jsonify
from flask_cors import CORS
from flask_jwt_extended import JWTManager
from flask_sqlalchemy import SQLAlchemy
from redis import Redis
from werkzeug.exceptions import RequestEntityTooLarge

db = SQLAlchemy()
jwt = JWTManager()


def create_app(test_config=None):
    app = Flask(__name__, instance_relative_config=True)
    exports_folder = Path(
        os.getenv("EXPORTS_FOLDER", str(Path(app.root_path).parent / "exports"))
    )
    if not exports_folder.is_absolute():
        exports_folder = Path(app.root_path).parent / exports_folder
    app.config.from_mapping(
        SECRET_KEY=os.getenv("SECRET_KEY", "local-development-secret"),
        SQLALCHEMY_DATABASE_URI=os.getenv(
            "DATABASE_URL", "sqlite:///ipo_guru.db"
        ),
        SQLALCHEMY_TRACK_MODIFICATIONS=False,
        JWT_SECRET_KEY=os.getenv(
            "JWT_SECRET_KEY", "local-development-jwt-secret-change-before-deployment"
        ),
        JWT_ACCESS_TOKEN_EXPIRES=900,
        JWT_REFRESH_TOKEN_EXPIRES=30 * 24 * 60 * 60,
        REDIS_URL=os.getenv("REDIS_URL", "redis://localhost:6379/0"),
        CELERY_BROKER_URL=os.getenv(
            "CELERY_BROKER_URL", "redis://localhost:6379/1"
        ),
        CELERY_RESULT_BACKEND=os.getenv(
            "CELERY_RESULT_BACKEND", "redis://localhost:6379/2"
        ),
        UPLOAD_FOLDER=os.getenv("UPLOAD_FOLDER")
        or str(Path(app.instance_path) / "uploads"),
        MAX_UPLOAD_SIZE=60 * 1024 * 1024,
        MAX_CONTENT_LENGTH=60 * 1024 * 1024 + 1024 * 1024,
        GEMINI_API_KEY=os.getenv("GEMINI_API_KEY", ""),
        GEMINI_MODEL=os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite"),
        POWERBI_TENANT_ID=os.getenv("POWERBI_TENANT_ID", ""),
        POWERBI_CLIENT_ID=os.getenv("POWERBI_CLIENT_ID", ""),
        POWERBI_CLIENT_SECRET=os.getenv("POWERBI_CLIENT_SECRET", ""),
        POWERBI_WORKSPACE_ID=os.getenv("POWERBI_WORKSPACE_ID", ""),
        POWERBI_DATASET_ID=os.getenv("POWERBI_DATASET_ID", ""),
        POWERBI_REPORT_ID=os.getenv("POWERBI_REPORT_ID", ""),
        EXPORTS_FOLDER=str(exports_folder.resolve()),
        CORS_ORIGINS=os.getenv("CORS_ORIGINS", "http://localhost:5173"),
    )
    if test_config:
        app.config.update(test_config)

    Path(app.instance_path).mkdir(parents=True, exist_ok=True)
    db.init_app(app)
    jwt.init_app(app)
    CORS(app, resources={r"/api/*": {"origins": app.config["CORS_ORIGINS"].split(",")}})
    app.extensions["redis"] = Redis.from_url(app.config["REDIS_URL"])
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

    @app.get("/api/health")
    def health():
        return jsonify(status="ok")

    @app.errorhandler(RequestEntityTooLarge)
    def handle_upload_too_large(_error):
        return jsonify(error="RHP PDF exceeds the 60 MB upload limit."), 413

    @app.cli.command("init-db")
    def init_db():
        """Create the database tables for a new local installation."""
        db.create_all()
        click.echo("Database tables created.")

    return app
