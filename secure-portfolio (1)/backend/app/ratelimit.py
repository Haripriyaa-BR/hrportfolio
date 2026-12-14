"""Redis-backed rate limiting. Fails CLOSED: if Redis is down, protected endpoints
answer 503 instead of silently running without protection."""
import logging

import redis
from fastapi import HTTPException

from .config import get_settings

log = logging.getLogger("security")
_client: redis.Redis | None = None


def get_redis() -> redis.Redis:
    global _client
    if _client is None and get_settings().redis_url.startswith("memory://"):
        # DEVELOPMENT ONLY (npm run dev): per-process counters, reset on restart.
        # Production/Docker uses real Redis; this must never be used there.
        try:
            import fakeredis
        except ImportError as exc:  # pragma: no cover
            raise RuntimeError("REDIS_URL=memory:// needs requirements-dev.txt installed") from exc
        _client = fakeredis.FakeRedis(decode_responses=True)
    if _client is None:
        _client = redis.Redis.from_url(
            get_settings().redis_url,
            socket_connect_timeout=2,
            socket_timeout=2,
            decode_responses=True,
        )
    return _client


def _unavailable() -> HTTPException:
    return HTTPException(503, "Service temporarily unavailable. Please try again shortly.")


def _too_many(retry_after: int) -> HTTPException:
    return HTTPException(
        429,
        "Too many requests. Please wait and try again.",
        headers={"Retry-After": str(max(retry_after, 1))},
    )


def hit(key: str, limit: int, window: int) -> None:
    """Count one attempt; raise 429 when over the limit."""
    try:
        r = get_redis()
        count = r.incr(key)
        ttl = r.ttl(key)
        if ttl < 0:
            r.expire(key, window)
            ttl = window
    except redis.RedisError:
        log.error("event=ratelimit_backend_down")
        raise _unavailable()
    if count > limit:
        log.warning("event=rate_limited key_type=%s", key.split(":")[1])
        raise _too_many(ttl)


def blocked(key: str, limit: int) -> None:
    """Raise 429 if the counter has already reached the limit (does not count)."""
    try:
        r = get_redis()
        count = int(r.get(key) or 0)
        ttl = r.ttl(key)
    except redis.RedisError:
        raise _unavailable()
    if count >= limit:
        log.warning("event=rate_limited key_type=%s", key.split(":")[1])
        raise _too_many(ttl)


def fail(key: str, window: int) -> None:
    try:
        r = get_redis()
        r.incr(key)
        if r.ttl(key) < 0:
            r.expire(key, window)
    except redis.RedisError:
        raise _unavailable()


def clear(key: str) -> None:
    try:
        get_redis().delete(key)
    except redis.RedisError:
        pass
