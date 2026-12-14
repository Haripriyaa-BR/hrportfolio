import os
import tempfile

os.environ.update(
    DATABASE_URL="sqlite+pysqlite:///:memory:",
    REDIS_URL="redis://localhost:6379/0",
    SECRET_KEY="k" * 8 + "unit-test-secret-0123456789abcdefXYZ",
    UPLOAD_DIR=tempfile.mkdtemp(prefix="uploads-"),
    TRUST_PROXY_HEADERS="true",
    ALLOWED_ORIGINS="http://localhost",
)

import fakeredis  # noqa: E402
import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from app import models, ratelimit  # noqa: E402,F401
from app.db import Base, get_engine  # noqa: E402
from app.main import app  # noqa: E402


@pytest.fixture(autouse=True)
def fresh_state(monkeypatch):
    engine = get_engine()
    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)
    fake = fakeredis.FakeRedis(decode_responses=True)
    monkeypatch.setattr(ratelimit, "_client", fake)
    yield


class Api:
    """Small helper that behaves like the browser app: fetches CSRF, sends Origin."""

    def __init__(self, ip: str = "10.0.0.1"):
        self.c = TestClient(app, base_url="http://localhost")
        self.ip = ip
        self.token = self.c.get("/api/auth/csrf").json()["csrf_token"]

    def headers(self, csrf=True, origin="http://localhost"):
        h = {"X-Client-IP": self.ip}
        if origin:
            h["Origin"] = origin
        if csrf:
            h["X-CSRF-Token"] = self.token
        return h

    def post(self, path, json=None, csrf=True, origin="http://localhost", **kw):
        return self.c.post(path, json=json, headers=self.headers(csrf, origin), **kw)

    def get(self, path):
        return self.c.get(path, headers={"X-Client-IP": self.ip})


def signup_payload(n=1, **over):
    p = {
        "display_name": f"Test User {n}",
        "email": f"user{n}@example.com",
        "username": f"user_{n}",
        "password": "correct-horse-battery-9",
        "confirm_password": "correct-horse-battery-9",
    }
    p.update(over)
    return p


@pytest.fixture
def api():
    return Api()


@pytest.fixture
def make_user():
    def _make(n=1, ip="10.0.0.1"):
        a = Api(ip)
        r = a.post("/api/auth/signup", signup_payload(n))
        assert r.status_code == 201, r.text
        r = a.post("/api/auth/login", {"identifier": f"user_{n}", "password": "correct-horse-battery-9"})
        assert r.status_code == 200, r.text
        return a

    return _make
