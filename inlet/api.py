"""The HTTP API. `just run` serves it on http://127.0.0.1:8000 (docs at /docs).

Twelve endpoints, each returning its own shape for now (no shared envelope yet).
"""

from __future__ import annotations

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from typing import Annotated, Any

from fastapi import Depends, FastAPI, HTTPException, status
from sqlmodel import col, select

from inlet import digest as digests
from inlet.auth import SessionDep, SettingsDep, hash_token, new_token, require_admin, require_ingest
from inlet.models import (
    ApiKey,
    ApiKeyCreate,
    ApiKeyIssued,
    ApiKeyRead,
    Digest,
    DigestRead,
    Scope,
    Signal,
    SignalCreate,
    SignalRead,
    SignalUpdate,
    Status,
)
from inlet.settings import get_settings


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    settings = app.dependency_overrides.get(get_settings, get_settings)()
    settings.require("admin_token")  # fail fast with a clear message, not a 401 later
    yield


app = FastAPI(title="Inlet", version="0.1.0", lifespan=lifespan)

Admin = Annotated[Scope, Depends(require_admin)]
Ingest = Annotated[Scope, Depends(require_ingest)]


def _signal_or_404(session: SessionDep, signal_id: int) -> Signal:
    signal = session.get(Signal, signal_id)
    if signal is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, f"no signal {signal_id}")
    return signal


def _valid_week(week: str) -> str:
    try:
        digests.parse_week(week)
    except ValueError as err:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, str(err)) from err
    return week


# 1
@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


# 2 - public ingest: author and body are untrusted from here on
@app.post("/signals", status_code=status.HTTP_201_CREATED, response_model=SignalRead)
def create_signal(payload: SignalCreate, session: SessionDep, _: Ingest) -> Signal:
    signal = Signal.model_validate(payload)
    session.add(signal)
    session.commit()
    session.refresh(signal)
    return signal


# 3
@app.get("/signals", response_model=list[SignalRead])
def list_signals(
    session: SessionDep, _: Admin, status: Status | None = None, limit: int = 100
) -> list[Signal]:
    stmt = select(Signal).order_by(col(Signal.created_at).desc()).limit(limit)
    if status is not None:
        stmt = stmt.where(Signal.status == status)
    return list(session.exec(stmt).all())


# 4 - private data: every signal, for backups and offline analysis
@app.get("/signals/export")
def export_signals(session: SessionDep, _: Admin) -> list[dict[str, Any]]:
    rows = session.exec(select(Signal).order_by(col(Signal.id))).all()
    return [SignalRead.model_validate(s).model_dump(mode="json") for s in rows]


# 5
@app.get("/signals/{signal_id}", response_model=SignalRead)
def get_signal(signal_id: int, session: SessionDep, _: Admin) -> Signal:
    return _signal_or_404(session, signal_id)


# 6
@app.patch("/signals/{signal_id}", response_model=SignalRead)
def update_signal(signal_id: int, payload: SignalUpdate, session: SessionDep, _: Admin) -> Signal:
    signal = _signal_or_404(session, signal_id)
    for field, value in payload.model_dump(exclude_unset=True).items():
        setattr(signal, field, value)
    session.add(signal)
    session.commit()
    session.refresh(signal)
    return signal


# 7
@app.get("/digests", response_model=list[DigestRead])
def list_digests(session: SessionDep, _: Admin) -> list[Digest]:
    return list(session.exec(select(Digest).order_by(col(Digest.week).desc())).all())


# 8
@app.get("/digests/{week}", response_model=DigestRead)
def get_digest(week: str, session: SessionDep, _: Admin) -> Digest:
    found = session.exec(select(Digest).where(Digest.week == _valid_week(week))).first()
    if found is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, f"no digest for {week}")
    return found


# 9 - builds and stores; posting to the webhook is `just digest`'s job
@app.post("/digests/{week}", response_model=DigestRead)
def build_digest(week: str, session: SessionDep, settings: SettingsDep, _: Admin) -> Digest:
    return digests.build_digest(session, _valid_week(week), settings.tz)


# 10
@app.get("/admin/keys", response_model=list[ApiKeyRead])
def list_keys(session: SessionDep, _: Admin) -> list[ApiKey]:
    return list(session.exec(select(ApiKey).order_by(col(ApiKey.id))).all())


# 11
@app.post("/admin/keys", status_code=status.HTTP_201_CREATED)
def create_key(payload: ApiKeyCreate, session: SessionDep, _: Admin) -> ApiKeyIssued:
    token = new_token()
    key = ApiKey(name=payload.name, scope=payload.scope, token_hash=hash_token(token))
    session.add(key)
    session.commit()
    session.refresh(key)
    return ApiKeyIssued(id=key.id or 0, name=key.name, scope=key.scope, token=token)


# 12
@app.post("/admin/keys/{key_id}/rotate")
def rotate_key(key_id: int, session: SessionDep, _: Admin) -> ApiKeyIssued:
    key = session.get(ApiKey, key_id)
    if key is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, f"no key {key_id}")
    token = new_token()
    key.token_hash = hash_token(token)
    session.add(key)
    session.commit()
    return ApiKeyIssued(id=key_id, name=key.name, scope=key.scope, token=token)
