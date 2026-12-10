import os
from pathlib import Path


class Config:
    SECRET_KEY = os.getenv("SECRET_KEY", "local-development-secret")
    SQLALCHEMY_DATABASE_URI = os.getenv("DATABASE_URL", "sqlite:///ipo_guru.db")
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    SQLALCHEMY_ENGINE_OPTIONS = {"pool_pre_ping": True}

    JWT_SECRET_KEY = os.getenv(
        "JWT_SECRET_KEY", "local-development-jwt-secret-change-before-deployment"
    )
    JWT_ACCESS_TOKEN_EXPIRES = 900
    JWT_REFRESH_TOKEN_EXPIRES = 30 * 24 * 60 * 60

    REDIS_URL = os.getenv("REDIS_URL", "redis://localhost:6379/0")
    CELERY_BROKER_URL = os.getenv(
        "CELERY_BROKER_URL", "redis://localhost:6379/1"
    )
    CELERY_RESULT_BACKEND = os.getenv(
        "CELERY_RESULT_BACKEND", "redis://localhost:6379/2"
    )

    RATELIMIT_ENABLED = os.getenv("RATELIMIT_ENABLED", "true").lower() == "true"
    RATELIMIT_STORAGE_URI = os.getenv("RATELIMIT_STORAGE_URI", REDIS_URL)
    RATELIMIT_DEFAULT = os.getenv("RATELIMIT_DEFAULT", "200 per hour")
    RATELIMIT_HEADERS_ENABLED = True

    MAX_UPLOAD_SIZE = 60 * 1024 * 1024
    MAX_CONTENT_LENGTH = MAX_UPLOAD_SIZE + 1024 * 1024
    MAX_PDF_PAGES = int(os.getenv("MAX_PDF_PAGES", "1200"))
    UPLOAD_FOLDER = os.getenv("UPLOAD_FOLDER")
    EXPORTS_FOLDER = os.getenv(
        "EXPORTS_FOLDER", str(Path(__file__).resolve().parent / "exports")
    )

    GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "")
    GEMINI_MODEL = os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite")

    POWERBI_TENANT_ID = os.getenv("POWERBI_TENANT_ID", "")
    POWERBI_CLIENT_ID = os.getenv("POWERBI_CLIENT_ID", "")
    POWERBI_CLIENT_SECRET = os.getenv("POWERBI_CLIENT_SECRET", "")
    POWERBI_WORKSPACE_ID = os.getenv("POWERBI_WORKSPACE_ID", "")
    POWERBI_DATASET_ID = os.getenv("POWERBI_DATASET_ID", "")
    POWERBI_REPORT_ID = os.getenv("POWERBI_REPORT_ID", "")

    CORS_ORIGINS = os.getenv("CORS_ORIGINS", "http://localhost:5173")
    TRUST_PROXY = os.getenv("TRUST_PROXY", "false").lower() == "true"
