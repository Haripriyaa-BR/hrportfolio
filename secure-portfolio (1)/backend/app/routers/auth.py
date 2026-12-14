import logging
from datetime import timedelta

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from sqlalchemy import or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from .. import ratelimit
from ..config import get_settings
from ..db import get_db
from ..deps import client_ip, verify_csrf
from ..models import User, UserSession, utcnow
from ..schemas import LoginIn, LoginOut, SignupIn, UserOut
from ..security import (
    csrf_token_valid,
    hash_password,
    make_csrf_token,
    needs_rehash,
    new_token,
    short_hash,
    token_hash,
    verify_password,
)

router = APIRouter(prefix="/auth", tags=["auth"])
log = logging.getLogger("security")


def _set_cookie(response: Response, name: str, value: str, max_age: int | None) -> None:
    response.set_cookie(
        name,
        value,
        max_age=max_age,
        httponly=True,
        secure=get_settings().cookie_secure,
        samesite="lax",
        path="/",
    )


@router.get("/csrf")
def csrf(request: Request, response: Response) -> dict[str, str]:
    """Hand out the CSRF token. The cookie is HttpOnly; JS keeps the token in memory."""
    s = get_settings()
    existing = request.cookies.get(s.csrf_cookie)
    if existing and csrf_token_valid(existing, s.secret_key):
        return {"csrf_token": existing}
    token = make_csrf_token(s.secret_key)
    _set_cookie(response, s.csrf_cookie, token, max_age=60 * 60 * 24 * 7)
    return {"csrf_token": token}


@router.post("/signup", status_code=201, dependencies=[Depends(verify_csrf)])
def signup(body: SignupIn, request: Request, db: Session = Depends(get_db)) -> dict[str, object]:
    s = get_settings()
    ip = client_ip(request)
    ratelimit.hit(f"rl:signup:ip:{ip}", s.rl_signup_ip_limit, s.rl_signup_ip_window)

    taken = db.scalar(
        select(User.id).where(or_(User.email == body.email, User.username == body.username))
    )
    conflict = HTTPException(409, "An account with that email or username already exists.")
    if taken:
        log.info("event=signup_duplicate ip=%s", ip)
        raise conflict
    user = User(
        display_name=body.display_name,
        email=body.email,
        username=body.username,
        password_hash=hash_password(body.password),
    )
    db.add(user)
    try:
        db.commit()  # unique constraints settle any race between two simultaneous signups
    except IntegrityError:
        db.rollback()
        raise conflict
    log.info("event=signup_ok user_id=%s ip=%s", user.id, ip)
    return {"ok": True, "message": "Account created. You can log in now."}


@router.post("/login", response_model=LoginOut, dependencies=[Depends(verify_csrf)])
def login(
    body: LoginIn, request: Request, response: Response, db: Session = Depends(get_db)
) -> LoginOut:
    s = get_settings()
    ip = client_ip(request)
    ident_key = f"rl:login_id:{short_hash(body.identifier)}"
    ratelimit.hit(f"rl:login_ip:{ip}", s.rl_login_ip_limit, s.rl_login_ip_window)
    ratelimit.blocked(ident_key, s.rl_login_ident_limit)

    user = db.scalar(
        select(User).where(or_(User.email == body.identifier, User.username == body.identifier))
    )
    ok = verify_password(user.password_hash if user else None, body.password)
    if not (user and ok and user.is_active):
        ratelimit.fail(ident_key, s.rl_login_ident_window)
        log.warning("event=login_failed ident=%s ip=%s", short_hash(body.identifier), ip)
        raise HTTPException(401, "Incorrect email/username or password.")

    ratelimit.clear(ident_key)
    if needs_rehash(user.password_hash):
        user.password_hash = hash_password(body.password)

    # Session fixation defence: never reuse an existing session id. Revoke whatever
    # the browser presented, then issue a brand-new random one.
    old = request.cookies.get(s.session_cookie)
    if old:
        prior = db.scalar(select(UserSession).where(UserSession.token_hash == token_hash(old)))
        if prior and prior.revoked_at is None:
            prior.revoked_at = utcnow()

    now = utcnow()
    token = new_token()
    sess = UserSession(
        user_id=user.id,
        token_hash=token_hash(token),
        created_at=now,
        last_seen_at=now,
        expires_at=now + timedelta(hours=s.session_absolute_hours),
        ip=ip,
        user_agent=request.headers.get("user-agent", "")[:255],
    )
    db.add(sess)
    db.commit()
    _set_cookie(response, s.session_cookie, token, max_age=s.session_absolute_hours * 3600)
    log.info("event=login_ok user_id=%s ip=%s", user.id, ip)
    return LoginOut(user=UserOut.model_validate(user), login_at=sess.created_at, expires_at=sess.expires_at)


@router.post("/logout", dependencies=[Depends(verify_csrf)])
def logout(request: Request, response: Response, db: Session = Depends(get_db)) -> dict[str, bool]:
    s = get_settings()
    token = request.cookies.get(s.session_cookie)
    if token:
        sess = db.scalar(select(UserSession).where(UserSession.token_hash == token_hash(token)))
        if sess and sess.revoked_at is None:
            sess.revoked_at = utcnow()
            db.commit()
            log.info("event=logout user_id=%s", sess.user_id)
    response.delete_cookie(s.session_cookie, path="/", secure=s.cookie_secure, httponly=True, samesite="lax")
    return {"ok": True}
