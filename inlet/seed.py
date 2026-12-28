"""`just setup` runs this: migrate the dev database, then load a sample week of signals.

The sample week is 2026-W46 (Mon 9 to Sun 15 November 2026, local time).
Safe to rerun: it migrates, and seeds only an empty database.
"""

from __future__ import annotations

import sys
from datetime import UTC, datetime
from pathlib import Path
from zoneinfo import ZoneInfo

from alembic import command
from alembic.config import Config
from sqlmodel import Session, select

from inlet.auth import hash_token
from inlet.db import make_engine
from inlet.models import ApiKey, Priority, Scope, Signal, Source, Status
from inlet.settings import get_settings

ROOT = Path(__file__).resolve().parent.parent
SAMPLE_WEEK = "2026-W46"
# Fake on purpose: lets you POST signals to a local `just run` without minting a key first.
DEV_INGEST_KEY = "inlet-dev-ingest-key"

# (local time, source, author, body, tags, status)
SAMPLE: list[tuple[str, Source, str, str, list[str], Status]] = [
    (
        "2026-11-09 00:30",
        Source.web,
        "Dana",
        "Export button does nothing on Safari.",
        ["bug"],
        Status.triaged,
    ),
    (
        "2026-11-09 10:15",
        Source.email,
        "lee@example.com",
        "Magic-link login emails arrive after the link has expired.",
        ["auth", "bug"],
        Status.triaged,
    ),
    (
        "2026-11-10 14:02",
        Source.web,
        "anonymous",
        "Please add a dark mode to the dashboard.",
        ["feature"],
        Status.triaged,
    ),
    (
        "2026-11-11 09:40",
        Source.api,
        "status-bot",
        "Login page took 9s to load from the EU.",
        ["auth"],
        Status.triaged,
    ),
    ("2026-11-12 08:05", Source.web, "anonymous", "BUY CHEAP WATCHES", [], Status.archived),
    (
        "2026-11-12 16:20",
        Source.web,
        "Priya",
        "The weekly digest is great, could it link to each signal?",
        ["feature"],
        Status.triaged,
    ),
    (
        "2026-11-13 11:05",
        Source.email,
        "sam@example.com",
        "Crash when uploading a CSV that has an empty row.",
        ["bug"],
        Status.triaged,
    ),
    ("2026-11-14 19:45", Source.web, "anonymous", "Love it, thanks!", [], Status.new),
    (
        "2026-11-15 09:12",
        Source.web,
        "Mo",
        "The app logs me out every ten minutes.",
        [],
        Status.new,
    ),
    (
        "2026-11-15 21:30",
        Source.email,
        "kim@example.com",
        "Can I pay yearly instead of monthly?",
        [],
        Status.new,
    ),
]

# Signals that aren't `normal` priority, by author.
SAMPLE_PRIORITY = {
    "lee@example.com": Priority.high,
    "sam@example.com": Priority.high,
    "anonymous": Priority.low,
}


def migrate(database_url: str) -> None:
    config = Config(str(ROOT / "alembic.ini"))
    config.attributes["database_url"] = database_url
    config.attributes["configure_logger"] = False
    command.upgrade(config, "head")


def to_utc(local: str, tz: ZoneInfo) -> datetime:
    return datetime.fromisoformat(local).replace(tzinfo=tz).astimezone(UTC)


def seed(session: Session, tz: ZoneInfo) -> int:
    """Load the sample signals and the dev ingest key. Returns how many signals were added."""
    if session.exec(select(Signal)).first() is not None:
        return 0
    for local, source, author, body, tags, status in SAMPLE:
        session.add(
            Signal(
                source=source,
                author=author,
                body=body,
                tags=tags,
                status=status,
                priority=SAMPLE_PRIORITY.get(author, Priority.normal),
                created_at=to_utc(local, tz),
            )
        )
    session.add(
        ApiKey(name="dev ingest", scope=Scope.ingest, token_hash=hash_token(DEV_INGEST_KEY))
    )
    session.commit()
    return len(SAMPLE)


def main() -> int:
    settings = get_settings()
    migrate(settings.database_url)
    print(f"migrated {settings.database_url} to head")
    with Session(make_engine(settings.database_url)) as session:
        added = seed(session, settings.tz)
    if added:
        print(f"seeded {added} signals (sample week {SAMPLE_WEEK}) and a dev ingest key")
    else:
        print("database already has signals; seed skipped")
    print(f"dev ingest key: {DEV_INGEST_KEY} (local only, not a secret)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
