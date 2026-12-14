import hmac
import ipaddress
from datetime import timedelta
from urllib.parse import urlsplit

from fastapi import Depends, HTTPException, Request
from sqlalchemy import select
from sqlalchemy.orm import Session

from .config import get_settings
from .db import get_db
from .models import User, UserSession, as_utc, utcnow
from .security import csrf_token_valid, token_hash


def client_ip(request: Request) -> str:
    s = get_settings()
    candidate = request.headers.get("x-client-ip") if s.trust_proxy_headers else None
    candidate = candidate or (request.client.host if request.client else "")
    try:
        return str(ipaddress.ip_address(candidate.strip()))
    except ValueError:
        return "0.0.0.0"


def verify_csrf(request: Request) -> None:
    """Origin check + signed double-submit token for every state-changing request."""
    if request.method in ("GET", "HEAD", "OPTIONS"):
        return
    s = get_settings()
    source = request.headers.get("origin")
    if not source:
        ref = request.headers.get("referer")
        if ref:
            p = urlsplit(ref)
            source = f"{p.scheme}://{p.netloc}"
    if not source or source.rstrip("/") not in s.origins:
        raise HTTPException(403, "Request origin not allowed")
    cookie = request.cookies.get(s.csrf_cookie)
    header = request.headers.get("x-csrf-token")
    if (
        not cookie
        or not header
        or not hmac.compare_digest(cookie, header)
        or not csrf_token_valid(cookie, s.secret_key)
    ):
        raise HTTPException(403, "Invalid or missing CSRF token")


def load_session(request: Request, db: Session) -> tuple[User, UserSession] | None:
    s = get_settings()
    token = request.cookies.get(s.session_cookie)
    if not token:
        return None
    sess = db.scalar(select(UserSession).where(UserSession.token_hash == token_hash(token)))
    if sess is None or sess.revoked_at is not None:
        return None
    now = utcnow()
    if as_utc(sess.expires_at) <= now:
        return None
    if as_utc(sess.last_seen_at) + timedelta(hours=s.session_idle_hours) <= now:
        return None
    user = db.get(User, sess.user_id)
    if user is None or not user.is_active:
        return None
    if now - as_utc(sess.last_seen_at) > timedelta(minutes=1):
        sess.last_seen_at = now
        db.commit()
    return user, sess


def require_session(
    request: Request, db: Session = Depends(get_db)
) -> tuple[User, UserSession]:
    found = load_session(request, db)
    if found is None:
        raise HTTPException(401, "Not authenticated")
    return found
