from collections.abc import Iterator

from sqlalchemy import create_engine
from sqlalchemy.engine import Engine
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker
from sqlalchemy.pool import StaticPool

from .config import get_settings


class Base(DeclarativeBase):
    pass


_engine: Engine | None = None
_factory: sessionmaker[Session] | None = None


def get_engine() -> Engine:
    global _engine
    if _engine is None:
        s = get_settings()
        if s.database_url.startswith("sqlite"):  # unit tests and `npm run dev` only
            kwargs = {"poolclass": StaticPool} if ":memory:" in s.database_url else {}
            _engine = create_engine(
                s.database_url, connect_args={"check_same_thread": False}, **kwargs
            )
        else:
            _engine = create_engine(
                s.database_url,
                pool_size=s.db_pool_size,
                max_overflow=s.db_max_overflow,
                pool_timeout=10,
                pool_pre_ping=True,
                pool_recycle=1800,
                connect_args={"connect_timeout": 5},
            )
    return _engine


def get_db() -> Iterator[Session]:
    global _factory
    if _factory is None:
        _factory = sessionmaker(bind=get_engine(), expire_on_commit=False)
    db = _factory()
    try:
        yield db
    finally:
        db.close()
