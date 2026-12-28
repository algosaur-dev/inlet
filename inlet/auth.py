"""Bearer-token auth. `ADMIN_TOKEN` or an admin key can administer; ingest keys can post."""

from __future__ import annotations

import hashlib
import hmac
import secrets
from typing import Annotated

from fastapi import Depends, Header, HTTPException, status
from sqlmodel import Session, select

from inlet.db import get_session
from inlet.models import ApiKey, Scope
from inlet.settings import Settings, get_settings


def hash_token(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def new_token() -> str:
    return "inlet_" + secrets.token_urlsafe(24)


def _bearer(authorization: str | None) -> str:
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "missing bearer token")
    return authorization.removeprefix("Bearer ").strip()


def _scope_for(token: str, session: Session, settings: Settings) -> Scope | None:
    if settings.admin_token and hmac.compare_digest(token, settings.admin_token):
        return Scope.admin
    key = session.exec(select(ApiKey).where(ApiKey.token_hash == hash_token(token))).first()
    return key.scope if key else None


SessionDep = Annotated[Session, Depends(get_session)]
SettingsDep = Annotated[Settings, Depends(get_settings)]


def require_ingest(
    session: SessionDep,
    settings: SettingsDep,
    authorization: Annotated[str | None, Header()] = None,
) -> Scope:
    scope = _scope_for(_bearer(authorization), session, settings)
    if scope is None:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "unknown token")
    return scope


def require_admin(
    session: SessionDep,
    settings: SettingsDep,
    authorization: Annotated[str | None, Header()] = None,
) -> Scope:
    scope = require_ingest(session, settings, authorization)
    if scope is not Scope.admin:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "admin scope required")
    return scope
