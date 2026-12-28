"""Shared fixtures: an in-memory database and an API client. Tests never read `.env`."""

from collections.abc import Iterator

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import Engine
from sqlalchemy.pool import StaticPool
from sqlmodel import Session, SQLModel, create_engine

from inlet.api import app
from inlet.auth import hash_token
from inlet.db import get_session
from inlet.models import ApiKey, Scope
from inlet.settings import Settings, get_settings

ADMIN = "test-admin-token"
INGEST = "test-ingest-token"


@pytest.fixture
def settings() -> Settings:
    return Settings(
        database_url="sqlite://",
        admin_token=ADMIN,
        webhook_token="test-webhook-token",
        digest_webhook_url="https://chat.example.invalid/hooks/test",
        inlet_timezone="Europe/Madrid",
    )


@pytest.fixture
def engine() -> Iterator[Engine]:
    engine = create_engine(
        "sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool
    )
    SQLModel.metadata.create_all(engine)
    yield engine
    engine.dispose()


@pytest.fixture
def session(engine: Engine) -> Iterator[Session]:
    with Session(engine) as session:
        yield session


@pytest.fixture
def client(engine: Engine, settings: Settings) -> Iterator[TestClient]:
    def override_session() -> Iterator[Session]:
        with Session(engine) as s:
            yield s

    with Session(engine) as s:
        s.add(ApiKey(name="test ingest", scope=Scope.ingest, token_hash=hash_token(INGEST)))
        s.commit()
    app.dependency_overrides[get_session] = override_session
    app.dependency_overrides[get_settings] = lambda: settings
    yield TestClient(app)
    app.dependency_overrides.clear()


@pytest.fixture
def admin() -> dict[str, str]:
    return {"Authorization": f"Bearer {ADMIN}"}


@pytest.fixture
def ingest() -> dict[str, str]:
    return {"Authorization": f"Bearer {INGEST}"}
