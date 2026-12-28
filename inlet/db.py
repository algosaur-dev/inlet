"""Database engine, sessions and small queries shared by the API and the CLIs."""

from __future__ import annotations

from collections.abc import Iterator
from functools import cache

from sqlalchemy import Engine, func
from sqlmodel import Session, col, create_engine, or_, select

from inlet.models import Signal
from inlet.settings import get_settings


def make_engine(database_url: str) -> Engine:
    connect_args = {"check_same_thread": False} if database_url.startswith("sqlite") else {}
    return create_engine(database_url, connect_args=connect_args)


@cache
def default_engine() -> Engine:
    return make_engine(get_settings().database_url)


def get_session() -> Iterator[Session]:
    """FastAPI dependency; tests override it with an in-memory database."""
    with Session(default_engine()) as session:
        yield session


def search_signals(session: Session, query: str, limit: int = 20) -> list[Signal]:
    """Case-insensitive text search over author and body, newest first."""
    pattern = f"%{query.lower()}%"
    stmt = (
        select(Signal)
        .where(
            or_(
                func.lower(col(Signal.body)).like(pattern),
                func.lower(col(Signal.author)).like(pattern),
            )
        )
        .order_by(col(Signal.created_at).desc())
        .limit(limit)
    )
    return list(session.exec(stmt).all())


def search(query: str, limit: int = 20) -> list[Signal]:
    """`search_signals` against the configured database."""
    with Session(default_engine()) as session:
        return search_signals(session, query, limit)
