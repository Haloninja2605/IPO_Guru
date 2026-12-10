import io
from pathlib import Path

import fitz
import pytest

from app import create_app, db
from app.models import IPOAnalysis
from app.security.pdf_sanitizer import PDFValidationError, sanitize_pdf


class HealthRedis:
    def exists(self, _key):
        return 0

    def ping(self):
        return True


def _write_pdf(path, page_count=1, **save_options):
    document = fitz.open()
    for _ in range(page_count):
        document.new_page()
    document.save(path, **save_options)
    document.close()
    return path


def test_sanitizer_accepts_a_clean_pdf(tmp_path):
    pdf_path = _write_pdf(tmp_path / "clean.pdf", page_count=2)

    assert sanitize_pdf(pdf_path, max_pages=2) == 2


@pytest.mark.parametrize(
    "content",
    [
        b"not a PDF",
        b"%PDF-1.4\nincomplete document",
    ],
)
def test_sanitizer_rejects_fake_or_incomplete_pdfs(tmp_path, content):
    pdf_path = tmp_path / "invalid.pdf"
    pdf_path.write_bytes(content)

    with pytest.raises(PDFValidationError):
        sanitize_pdf(pdf_path)


def test_sanitizer_rejects_encrypted_pdf(tmp_path):
    pdf_path = _write_pdf(
        tmp_path / "encrypted.pdf",
        encryption=fitz.PDF_ENCRYPT_AES_256,
        owner_pw="owner-password",
        user_pw="user-password",
    )

    with pytest.raises(PDFValidationError, match="Encrypted"):
        sanitize_pdf(pdf_path)


def test_sanitizer_rejects_pdf_over_page_limit(tmp_path):
    pdf_path = _write_pdf(tmp_path / "many-pages.pdf", page_count=2)

    with pytest.raises(PDFValidationError, match="too many pages"):
        sanitize_pdf(pdf_path, max_pages=1)


def test_sanitizer_rejects_active_content_anywhere_in_file(tmp_path):
    pdf_path = _write_pdf(tmp_path / "active.pdf")
    with pdf_path.open("ab") as pdf_file:
        pdf_file.write(b"\n/JavaScript (app.launchURL('https://example.invalid'))")

    with pytest.raises(PDFValidationError, match="active content"):
        sanitize_pdf(pdf_path)


def test_sanitizer_finds_active_token_split_across_read_chunks(tmp_path):
    pdf_path = _write_pdf(tmp_path / "split-token.pdf")
    chunk_size = 1024 * 1024
    padding_size = chunk_size - pdf_path.stat().st_size - len(b"/Java")
    with pdf_path.open("ab") as pdf_file:
        pdf_file.write(b"A" * padding_size)
        pdf_file.write(b"/JavaScript")

    with pytest.raises(PDFValidationError, match="active content"):
        sanitize_pdf(pdf_path)


def test_upload_removes_invalid_pdf_before_creating_analysis(
    app, client, registered_user
):
    response = client.post(
        "/api/rhp/upload",
        headers={"Authorization": f"Bearer {registered_user['access_token']}"},
        data={"file": (io.BytesIO(b"%PDF-1.4\nbroken"), "broken.pdf")},
        content_type="multipart/form-data",
    )

    assert response.status_code == 400
    assert list(Path(app.config["UPLOAD_FOLDER"]).glob("*")) == []
    with app.app_context():
        assert db.session.query(IPOAnalysis).count() == 0


def test_health_includes_database_redis_and_security_headers(client):
    response = client.get("/api/health")

    assert response.status_code == 200
    assert response.get_json() == {
        "status": "ok",
        "checks": {"database": "ok", "redis": "ok"},
    }
    assert response.headers["X-Content-Type-Options"] == "nosniff"
    assert response.headers["X-Frame-Options"] == "DENY"
    assert response.headers["Referrer-Policy"] == "strict-origin-when-cross-origin"
    assert "camera=()" in response.headers["Permissions-Policy"]


def test_health_reports_redis_unavailable(app, client, monkeypatch):
    def fail_ping():
        raise RuntimeError("Redis unavailable")

    monkeypatch.setattr(app.extensions["redis"], "ping", fail_ping)
    response = client.get("/api/health")

    assert response.status_code == 503
    assert response.get_json()["checks"]["redis"] == "unavailable"


def test_authentication_rate_limit_returns_json(client):
    responses = [
        client.post(
            "/api/auth/login",
            json={"email": "unknown@example.com", "password": "wrong-password"},
        )
        for _ in range(11)
    ]

    assert [response.status_code for response in responses].count(429) == 1
    limited_response = next(response for response in responses if response.status_code == 429)
    assert limited_response.is_json
    assert "Too many requests" in limited_response.get_json()["error"]


def test_health_endpoint_is_exempt_from_default_rate_limit(tmp_path):
    app = create_app(
        {
            "TESTING": True,
            "SQLALCHEMY_DATABASE_URI": "sqlite://",
            "REDIS_URL": "redis://localhost:6379/0",
            "RATELIMIT_ENABLED": True,
            "RATELIMIT_STORAGE_URI": "memory://",
            "RATELIMIT_DEFAULT": "1 per minute",
            "UPLOAD_FOLDER": str(tmp_path / "uploads"),
            "EXPORTS_FOLDER": str(tmp_path / "exports"),
        }
    )
    app.extensions["redis"] = HealthRedis()
    with app.app_context():
        db.create_all()

    try:
        client = app.test_client()
        assert client.get("/api/health").status_code == 200
        assert client.get("/api/health").status_code == 200
    finally:
        with app.app_context():
            db.session.remove()
            db.drop_all()
