import redis
from sqlalchemy import select

from app import ratelimit
from app.db import get_engine
from app.models import User, UserSession
from sqlalchemy.orm import Session

from .conftest import Api, signup_payload


def test_signup_stores_argon2id_hash_not_plaintext(api):
    r = api.post("/api/auth/signup", signup_payload())
    assert r.status_code == 201
    with Session(get_engine()) as db:
        u = db.scalar(select(User))
        assert u.password_hash.startswith("$argon2id$")
        assert "correct-horse" not in u.password_hash
        assert u.email == "user1@example.com"


def test_duplicate_email_and_username_rejected(api):
    assert api.post("/api/auth/signup", signup_payload(1)).status_code == 201
    dup_email = api.post("/api/auth/signup", signup_payload(2, email="USER1@example.com"))
    dup_user = api.post("/api/auth/signup", signup_payload(3, username="User_1"))
    assert dup_email.status_code == 409 and dup_user.status_code == 409
    with Session(get_engine()) as db:
        assert len(db.scalars(select(User)).all()) == 1


def test_weak_password_rejected_and_never_echoed(api):
    r = api.post("/api/auth/signup", signup_payload(password="short1", confirm_password="short1"))
    assert r.status_code == 422
    assert "short1" not in r.text
    assert r.json()["errors"]


def test_password_mismatch_and_bad_username(api):
    assert api.post("/api/auth/signup", signup_payload(confirm_password="different-pass-123")).status_code == 422
    assert api.post("/api/auth/signup", signup_payload(username="bad name!")).status_code == 422
    assert api.post("/api/auth/signup", signup_payload(email="not-an-email")).status_code == 422


def test_login_success_cookie_flags_and_login_time(make_user):
    a = make_user(1)
    r = a.post("/api/auth/login", {"identifier": "user1@example.com", "password": "correct-horse-battery-9"})
    assert r.status_code == 200
    body = r.json()
    assert body["user"]["display_name"] == "Test User 1"
    assert body["login_at"].endswith("Z")
    set_cookie = [v for k, v in r.headers.multi_items() if k == "set-cookie" and v.startswith("sid=")][0].lower()
    assert "httponly" in set_cookie and "samesite=lax" in set_cookie and "path=/" in set_cookie
    assert "secure" not in set_cookie  # HTTP mode


def test_login_errors_are_generic(make_user):
    a = make_user(1)
    wrong = a.post("/api/auth/login", {"identifier": "user_1", "password": "wrong-password-123"})
    unknown = a.post("/api/auth/login", {"identifier": "nobody", "password": "wrong-password-123"})
    assert wrong.status_code == unknown.status_code == 401
    assert wrong.json() == unknown.json()


def test_session_persists_then_logout_revokes(make_user):
    a = make_user(1)
    assert a.get("/api/account/me").status_code == 200
    assert a.get("/api/account/me").json()["user"]["username"] == "user_1"
    assert a.post("/api/auth/logout").status_code == 200
    assert a.get("/api/account/me").status_code == 401
    with Session(get_engine()) as db:
        assert db.scalar(select(UserSession)).revoked_at is not None


def test_revoked_cookie_cannot_be_replayed(make_user):
    a = make_user(1)
    stolen = a.c.cookies.get("sid")
    a.post("/api/auth/logout")
    b = Api()
    b.c.cookies.set("sid", stolen)
    assert b.get("/api/account/me").status_code == 401


def test_login_rotates_session_id(make_user):
    a = make_user(1)
    first = a.c.cookies.get("sid")
    r = a.post("/api/auth/login", {"identifier": "user_1", "password": "correct-horse-battery-9"})
    assert r.status_code == 200
    assert a.c.cookies.get("sid") != first
    b = Api()
    b.c.cookies.set("sid", first)
    assert b.get("/api/account/me").status_code == 401


def test_protected_endpoints_reject_anonymous(api):
    assert api.get("/api/account/me").status_code == 401
    assert api.get("/api/account/files").status_code == 401
    assert api.post("/api/account/profile", {"display_name": "Zed"}).status_code == 401


def test_csrf_enforced(make_user):
    a = make_user(1)
    assert a.post("/api/account/profile", {"display_name": "Mallory"}, csrf=False).status_code == 403
    assert a.post("/api/account/profile", {"display_name": "Mallory"}, origin="http://evil.example").status_code == 403
    assert a.post("/api/account/profile", {"display_name": "Mallory"}, origin=None).status_code == 403
    a.token = "forged.token"
    assert a.post("/api/account/profile", {"display_name": "Mallory"}).status_code == 403
    assert a.get("/api/account/me").json()["user"]["display_name"] == "Test User 1"


def test_login_requires_csrf(api):
    r = api.post("/api/auth/login", {"identifier": "x", "password": "y"}, csrf=False)
    assert r.status_code == 403


def test_login_ip_rate_limit(api):
    codes = [api.post("/api/auth/login", {"identifier": f"ghost{i}", "password": "nope-nope-nope1"}).status_code for i in range(12)]
    assert codes[:10] == [401] * 10
    assert 429 in codes[10:]


def test_identifier_lockout_is_temporary_and_not_account_revealing(api):
    for _ in range(5):
        assert api.post("/api/auth/login", {"identifier": "victim", "password": "bad-bad-bad-12"}).status_code == 401
    r = api.post("/api/auth/login", {"identifier": "victim", "password": "bad-bad-bad-12"})
    assert r.status_code == 429 and "Retry-After" in r.headers  # same for existing and non-existing accounts


def test_signup_rate_limit(api):
    codes = [api.post("/api/auth/signup", signup_payload(i)).status_code for i in range(12)]
    assert codes.count(201) == 10 and codes[-1] == 429


def test_rate_limit_fails_closed_when_redis_down(api, monkeypatch):
    class Dead:
        def incr(self, *a, **k):
            raise redis.ConnectionError("down")

    monkeypatch.setattr(ratelimit, "_client", Dead())
    assert api.post("/api/auth/login", {"identifier": "a", "password": "b"}).status_code == 503


def test_profile_update(make_user):
    a = make_user(1)
    r = a.post("/api/account/profile", {"display_name": "New Name"})
    assert r.status_code == 200 and r.json()["display_name"] == "New Name"
    assert a.post("/api/account/profile", {"display_name": "x"}).status_code == 422


def test_cross_user_session_revoke_denied(make_user):
    a, b = make_user(1, "10.0.0.1"), make_user(2, "10.0.0.2")
    b_session = b.get("/api/account/me").json()["sessions"][0]["id"]
    assert a.post(f"/api/account/sessions/{b_session}/revoke").status_code == 404
    assert b.get("/api/account/me").status_code == 200
    me = a.get("/api/account/me").json()
    assert all(s["id"] != b_session for s in me["sessions"])


def test_me_never_exposes_other_users(make_user):
    a, _ = make_user(1, "10.0.0.1"), make_user(2, "10.0.0.2")
    text = a.get("/api/account/me").text
    assert "user2@example.com" not in text and "password" not in text.lower()


def test_health_and_ready(api):
    assert api.get("/api/health").json() == {"status": "ok"}
    assert api.get("/api/ready").status_code == 200
