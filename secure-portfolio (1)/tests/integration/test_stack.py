"""Integration tests that run INSIDE Docker against the real edge -> WAF -> web -> backend chain.
Run with:  .\scripts\test.ps1   (resets rate-limit counters first)
Test order matters: the rate-limit test is last so it cannot disturb the others."""
import os
import re
import socket
import uuid

import httpx
import pytest

BASE = os.environ.get("BASE_URL", "http://edge:8080")
ORIGIN = os.environ.get("ORIGIN", "http://localhost")
WAF_MODE = os.environ.get("EXPECT_WAF_MODE", "DetectionOnly")
PW = "integration-pass-2026"
RUN = uuid.uuid4().hex[:8]


class Client:
    def __init__(self):
        self.c = httpx.Client(base_url=BASE, headers={"Origin": ORIGIN}, timeout=15)
        self.token = self.c.get("/api/auth/csrf").json()["csrf_token"]

    def post(self, path, json=None, csrf=True, **kw):
        h = {"X-CSRF-Token": self.token} if csrf else {}
        return self.c.post(path, json=json, headers=h, **kw)


def user(n):
    return {
        "display_name": f"Integration {n}", "email": f"it-{RUN}-{n}@example.com", "username": f"it_{RUN}_{n}",
        "password": PW, "confirm_password": PW,
    }


@pytest.fixture(scope="module")
def alice():
    c = Client()
    assert c.post("/api/auth/signup", user("a")).status_code == 201
    return c


@pytest.fixture(scope="module")
def bob():
    c = Client()
    assert c.post("/api/auth/signup", user("b")).status_code == 201
    r = c.post("/api/auth/login", {"identifier": user("b")["username"], "password": PW})
    assert r.status_code == 200
    return c


def test_portfolio_loads_not_blank():
    c = httpx.Client(base_url=BASE, timeout=15)
    r = c.get("/")
    assert r.status_code == 200 and '<div id="root">' in r.text
    js = re.search(r'src="(/assets/[^"]+\.js)"', r.text).group(1)
    assert c.get(js).status_code == 200


def test_security_headers_present():
    h = httpx.get(BASE + "/", timeout=15).headers
    assert "frame-ancestors 'none'" in h["content-security-policy"]
    assert h["x-content-type-options"] == "nosniff"
    assert "permissions-policy" in h and "referrer-policy" in h
    assert "strict-transport-security" not in h  # HSTS only when HTTPS is real
    assert "nginx/" not in h.get("server", "")


def test_api_docs_not_public():
    assert httpx.get(BASE + "/api/docs", timeout=15).status_code in (404, 403)


def test_internal_services_unreachable_from_edge_network():
    for host, port in (("backend", 8000), ("db", 5432), ("redis", 6379), ("web", 8080)):
        with pytest.raises(OSError):
            socket.create_connection((host, port), timeout=3)


def test_signup_login_session_logout(alice):
    bad = alice.post("/api/auth/login", {"identifier": user("a")["username"], "password": "wrong-password-1"})
    missing = alice.post("/api/auth/login", {"identifier": "nobody-" + RUN, "password": "wrong-password-1"})
    assert bad.status_code == missing.status_code == 401 and bad.json() == missing.json()

    dup = alice.post("/api/auth/signup", user("a"))
    assert dup.status_code == 409

    r = alice.post("/api/auth/login", {"identifier": user("a")["email"], "password": PW})
    assert r.status_code == 200
    assert r.json()["user"]["display_name"] == "Integration a" and r.json()["login_at"].endswith("Z")
    cookie = [v for k, v in r.headers.multi_items() if k == "set-cookie" and v.startswith("sid=")][0].lower()
    assert "httponly" in cookie and "samesite=lax" in cookie

    assert alice.c.get("/api/account/me").status_code == 200
    assert alice.post("/api/account/profile", {"display_name": "A Renamed"}, csrf=False).status_code == 403
    assert alice.post("/api/auth/logout").status_code == 200
    assert alice.c.get("/api/account/me").status_code == 401


def test_protected_api_rejects_anonymous():
    assert httpx.get(BASE + "/api/account/me", timeout=15).status_code == 401


def test_cross_user_isolation(bob):
    other = Client()
    assert other.post("/api/auth/signup", user("c")).status_code == 201
    assert other.post("/api/auth/login", {"identifier": user("c")["username"], "password": PW}).status_code == 200
    sid = bob.c.get("/api/account/me").json()["sessions"][0]["id"]
    assert other.post(f"/api/account/sessions/{sid}/revoke").status_code == 404
    assert bob.c.get("/api/account/me").status_code == 200


def test_waf_in_traffic_path():
    r = httpx.get(BASE + "/", params={"q": "<script>alert(1)</script>"}, timeout=15)
    if WAF_MODE == "On":
        assert r.status_code == 403
    else:  # DetectionOnly: request passes, but scripts\waf-test.ps1 shows the log entry
        assert r.status_code == 200


def test_zz_rate_limit_triggers():
    c = Client()
    codes = [
        c.post("/api/auth/login", {"identifier": f"nobody-{RUN}-{i}", "password": "wrong-password-1"}).status_code
        for i in range(40)
    ]
    assert 429 in codes
