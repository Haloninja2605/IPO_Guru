import pytest

from app import create_app, db


class FakeRedis:
    def __init__(self):
        self.values = {}

    def exists(self, key):
        return int(key in self.values)

    def set(self, key, value, ex=None):
        self.values[key] = value

    def get(self, key):
        return self.values.get(key)

    def setex(self, key, _seconds, value):
        self.values[key] = value

    def delete(self, key):
        return int(self.values.pop(key, None) is not None)

    def ping(self):
        return True


@pytest.fixture
def app(tmp_path):
    app = create_app(
        {
            "TESTING": True,
            "SQLALCHEMY_DATABASE_URI": "sqlite://",
            "JWT_SECRET_KEY": "test-secret-key-with-at-least-thirty-two-characters",
            "CORS_ORIGINS": "http://localhost:5173",
            "CELERY_BROKER_URL": "memory://",
            "CELERY_RESULT_BACKEND": "cache+memory://",
            "RATELIMIT_ENABLED": True,
            "RATELIMIT_STORAGE_URI": "memory://",
            "UPLOAD_FOLDER": str(tmp_path / "uploads"),
            "EXPORTS_FOLDER": str(tmp_path / "exports"),
        }
    )
    app.extensions["redis"] = FakeRedis()
    with app.app_context():
        db.create_all()
        yield app
        db.session.remove()
        db.drop_all()


@pytest.fixture
def client(app):
    return app.test_client()


@pytest.fixture
def registered_user(client):
    response = client.post(
        "/api/auth/register",
        json={
            "full_name": "Test Investor",
            "email": "investor@example.com",
            "investor_profile": "BOTH",
            "password": "secure-password",
            "terms_accepted": True,
        },
    )
    assert response.status_code == 201
    return client.post(
        "/api/auth/login",
        json={"email": "INVESTOR@example.com", "password": "secure-password"},
    ).get_json()
