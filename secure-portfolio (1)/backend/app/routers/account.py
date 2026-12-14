import os
import re
import unicodedata
import uuid
from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException, Request, Response, UploadFile
from fastapi.responses import FileResponse
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from .. import ratelimit
from ..config import get_settings
from ..db import get_db
from ..deps import require_session, verify_csrf
from ..models import UploadedFile, User, UserSession, as_utc, utcnow
from ..schemas import FileOut, MeOut, ProfileIn, SessionOut, UserOut

router = APIRouter(prefix="/account", tags=["account"])

# extension -> (canonical extension, content type)
ALLOWED = {
    "png": ("png", "image/png"),
    "jpg": ("jpg", "image/jpeg"),
    "jpeg": ("jpg", "image/jpeg"),
    "pdf": ("pdf", "application/pdf"),
}


def sniff(data: bytes) -> str | None:
    if data.startswith(b"\x89PNG\r\n\x1a\n"):
        return "image/png"
    if data[:3] == b"\xff\xd8\xff":
        return "image/jpeg"
    if data[:5] == b"%PDF-":
        return "application/pdf"
    return None


def safe_display_name(raw: str | None) -> str:
    name = (raw or "file").replace("\\", "/").split("/")[-1]
    name = "".join(c for c in unicodedata.normalize("NFC", name) if not unicodedata.category(c).startswith("C"))
    name = re.sub(r"\s+", " ", name).strip().lstrip(".")
    return (name or "file")[:120]


def _throttle(user: User) -> None:
    s = get_settings()
    ratelimit.hit(f"rl:user:{user.id}", s.rl_user_limit, s.rl_user_window)


@router.get("/me", response_model=MeOut)
def me(ctx: tuple[User, UserSession] = Depends(require_session), db: Session = Depends(get_db)) -> MeOut:
    user, current = ctx
    now = utcnow()
    rows = db.scalars(
        select(UserSession)
        .where(UserSession.user_id == user.id, UserSession.revoked_at.is_(None))
        .order_by(UserSession.created_at.desc())
    ).all()
    sessions = [
        SessionOut(
            id=r.id, created_at=r.created_at, last_seen_at=r.last_seen_at, expires_at=r.expires_at,
            ip=r.ip, user_agent=r.user_agent, current=(r.id == current.id),
        )
        for r in rows
        if as_utc(r.expires_at) > now
    ]
    return MeOut(user=UserOut.model_validate(user), login_at=current.created_at, sessions=sessions)


@router.post("/profile", response_model=UserOut, dependencies=[Depends(verify_csrf)])
def update_profile(
    body: ProfileIn, ctx: tuple[User, UserSession] = Depends(require_session), db: Session = Depends(get_db)
) -> UserOut:
    user, _ = ctx
    _throttle(user)
    user.display_name = body.display_name
    db.commit()
    return UserOut.model_validate(user)


@router.post("/sessions/{session_id}/revoke", dependencies=[Depends(verify_csrf)])
def revoke_session(
    session_id: uuid.UUID,
    response: Response,
    ctx: tuple[User, UserSession] = Depends(require_session),
    db: Session = Depends(get_db),
) -> dict[str, bool]:
    user, current = ctx
    _throttle(user)
    target = db.scalar(
        select(UserSession).where(
            UserSession.id == session_id, UserSession.user_id == user.id, UserSession.revoked_at.is_(None)
        )
    )
    if target is None:  # includes "belongs to someone else": same answer, no information leaked
        raise HTTPException(404, "Session not found")
    target.revoked_at = utcnow()
    db.commit()
    if target.id == current.id:
        s = get_settings()
        response.delete_cookie(s.session_cookie, path="/", secure=s.cookie_secure, httponly=True, samesite="lax")
    return {"ok": True}


@router.get("/files", response_model=list[FileOut])
def list_files(ctx: tuple[User, UserSession] = Depends(require_session), db: Session = Depends(get_db)):
    user, _ = ctx
    return db.scalars(
        select(UploadedFile).where(UploadedFile.user_id == user.id).order_by(UploadedFile.created_at.desc())
    ).all()


@router.post("/files", response_model=FileOut, status_code=201, dependencies=[Depends(verify_csrf)])
async def upload_file(
    file: UploadFile,
    ctx: tuple[User, UserSession] = Depends(require_session),
    db: Session = Depends(get_db),
) -> UploadedFile:
    s = get_settings()
    user, _ = ctx
    _throttle(user)

    count = db.scalar(select(func.count()).select_from(UploadedFile).where(UploadedFile.user_id == user.id)) or 0
    if count >= s.upload_max_files_per_user:
        raise HTTPException(409, f"File limit reached ({s.upload_max_files_per_user}). Delete a file first.")

    data = await file.read(s.upload_max_bytes + 1)
    if len(data) > s.upload_max_bytes:
        raise HTTPException(413, f"File too large (limit {s.upload_max_bytes // 1024} KB).")
    if not data:
        raise HTTPException(400, "File is empty.")

    display = safe_display_name(file.filename)
    ext = display.rsplit(".", 1)[-1].lower() if "." in display else ""
    detected = sniff(data)
    if ext not in ALLOWED or detected is None or ALLOWED[ext][1] != detected:
        raise HTTPException(415, "Only PNG, JPEG and PDF files whose contents match their extension are accepted.")
    declared = (file.content_type or "").split(";")[0].strip().lower()
    if declared and declared not in ("application/octet-stream", detected):
        raise HTTPException(415, "Declared file type does not match the file contents.")

    stored = f"{uuid.uuid4().hex}.{ALLOWED[ext][0]}"
    root = Path(s.upload_dir)
    root.mkdir(parents=True, exist_ok=True)
    path = root / stored
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(fd, "wb") as fh:
        fh.write(data)
    rec = UploadedFile(
        user_id=user.id, original_name=display, stored_name=stored, content_type=detected, size_bytes=len(data)
    )
    db.add(rec)
    try:
        db.commit()
    except Exception:
        db.rollback()
        path.unlink(missing_ok=True)
        raise
    return rec


def _owned_file(db: Session, user: User, file_id: uuid.UUID) -> UploadedFile:
    rec = db.scalar(select(UploadedFile).where(UploadedFile.id == file_id, UploadedFile.user_id == user.id))
    if rec is None:
        raise HTTPException(404, "File not found")
    return rec


@router.get("/files/{file_id}")
def download_file(
    file_id: uuid.UUID, ctx: tuple[User, UserSession] = Depends(require_session), db: Session = Depends(get_db)
) -> FileResponse:
    user, _ = ctx
    rec = _owned_file(db, user, file_id)
    root = Path(get_settings().upload_dir).resolve()
    path = (root / rec.stored_name).resolve()
    if root not in path.parents or not path.is_file():
        raise HTTPException(404, "File not found")
    return FileResponse(
        path,
        media_type=rec.content_type,
        filename=rec.original_name,
        content_disposition_type="attachment",
        headers={"X-Content-Type-Options": "nosniff"},
    )


@router.post("/files/{file_id}/delete", dependencies=[Depends(verify_csrf)])
def delete_file(
    file_id: uuid.UUID, ctx: tuple[User, UserSession] = Depends(require_session), db: Session = Depends(get_db)
) -> dict[str, bool]:
    user, _ = ctx
    _throttle(user)
    rec = _owned_file(db, user, file_id)
    root = Path(get_settings().upload_dir).resolve()
    stored = rec.stored_name
    db.delete(rec)
    db.commit()
    (root / stored).unlink(missing_ok=True)
    return {"ok": True}
