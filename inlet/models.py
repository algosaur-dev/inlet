"""Tables (`signals`, `digests`, `api_keys`) and the API's request/response shapes."""

from __future__ import annotations

from datetime import UTC, datetime
from enum import StrEnum

from sqlalchemy import JSON, Column
from sqlmodel import Field, SQLModel


def utcnow() -> datetime:
    """Timestamps are stored in UTC; convert to local time only at the edges."""
    return datetime.now(UTC)


class Source(StrEnum):
    web = "web"
    email = "email"
    api = "api"


class Status(StrEnum):
    new = "new"
    triaged = "triaged"
    archived = "archived"


class Priority(StrEnum):
    low = "low"
    normal = "normal"
    high = "high"


class Scope(StrEnum):
    ingest = "ingest"
    admin = "admin"


class Signal(SQLModel, table=True):
    """One incoming item. `author` and `body` are untrusted user content."""

    __tablename__ = "signals"

    id: int | None = Field(default=None, primary_key=True)
    source: Source
    author: str
    body: str
    created_at: datetime = Field(default_factory=utcnow, index=True)
    status: Status = Field(default=Status.new)
    tags: list[str] = Field(default_factory=list, sa_column=Column(JSON, nullable=False))
    priority: Priority = Field(default=Priority.normal)


class Digest(SQLModel, table=True):
    """A weekly roll-up, e.g. week `2026-W46`."""

    __tablename__ = "digests"

    id: int | None = Field(default=None, primary_key=True)
    week: str = Field(index=True, unique=True)
    summary: str
    signal_ids: list[int] = Field(default_factory=list, sa_column=Column(JSON, nullable=False))
    created_at: datetime = Field(default_factory=utcnow)


class ApiKey(SQLModel, table=True):
    """A token that may post signals (`ingest`) or administer (`admin`). Only the hash is stored."""

    __tablename__ = "api_keys"

    id: int | None = Field(default=None, primary_key=True)
    name: str
    scope: Scope
    token_hash: str = Field(index=True, unique=True)


# --- API shapes -------------------------------------------------------------


class SignalCreate(SQLModel):
    source: Source = Source.web
    author: str = Field(min_length=1, max_length=200)
    body: str = Field(min_length=1, max_length=5000)
    tags: list[str] = Field(default_factory=list)
    priority: Priority = Priority.normal


class SignalUpdate(SQLModel):
    status: Status | None = None
    tags: list[str] | None = None
    priority: Priority | None = None


class SignalRead(SQLModel):
    id: int
    source: Source
    author: str
    body: str
    created_at: datetime
    status: Status
    tags: list[str]
    priority: Priority


class DigestRead(SQLModel):
    id: int
    week: str
    summary: str
    signal_ids: list[int]
    created_at: datetime


class ApiKeyCreate(SQLModel):
    name: str = Field(min_length=1, max_length=100)
    scope: Scope = Scope.ingest


class ApiKeyRead(SQLModel):
    id: int
    name: str
    scope: Scope


class ApiKeyIssued(ApiKeyRead):
    """Returned once, on create or rotate: the plain token is never shown again."""

    token: str
