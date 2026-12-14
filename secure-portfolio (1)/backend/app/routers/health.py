import redis
from fastapi import APIRouter, HTTPException
from sqlalchemy import text

from ..db import get_engine
from ..ratelimit import get_redis

router = APIRouter(tags=["health"])


@router.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@router.get("/ready")
def ready() -> dict[str, str]:
    try:
        with get_engine().connect() as conn:
            conn.execute(text("SELECT 1"))
        get_redis().ping()
    except Exception as exc:  # noqa: BLE001 - report only generic info
        raise HTTPException(503, "Dependency unavailable") from exc
    return {"status": "ready"}
