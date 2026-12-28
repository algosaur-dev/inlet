from datetime import UTC, datetime, timedelta
from zoneinfo import ZoneInfo

import pytest
from sqlmodel import Session

from inlet.digest import (
    build_digest,
    current_week,
    parse_week,
    render_digest,
    signals_for_week,
    summarize,
    week_bounds,
)
from inlet.models import Priority, Signal, Source, Status, utcnow

MADRID = ZoneInfo("Europe/Madrid")


def add(session: Session, created_at: datetime, **fields: object) -> Signal:
    values: dict[str, object] = {"source": Source.web, "author": "a", "body": "b", **fields}
    signal = Signal(created_at=created_at, **values)
    session.add(signal)
    session.commit()
    session.refresh(signal)
    return signal


def test_parse_week_rejects_garbage() -> None:
    assert parse_week("2026-W46") == (2026, 46)
    for bad in ["2026-46", "W46", "2026-W54"]:
        with pytest.raises(ValueError):
            parse_week(bad)


def test_week_bounds_are_local_mondays_in_utc() -> None:
    start, end = week_bounds("2026-W46", MADRID)
    # Madrid is UTC+1 in November: Monday 00:00 local is Sunday 23:00 UTC
    assert start == datetime(2026, 11, 8, 23, 0, tzinfo=UTC)
    assert end == datetime(2026, 11, 15, 23, 0, tzinfo=UTC)


def test_signals_for_week_keeps_the_week_and_drops_archived(session: Session) -> None:
    inside = add(session, datetime(2026, 11, 11, 12, 0, tzinfo=UTC))
    add(session, datetime(2026, 11, 11, 13, 0, tzinfo=UTC), status=Status.archived)
    add(session, datetime(2026, 11, 2, 12, 0, tzinfo=UTC))  # the week before
    assert [s.id for s in signals_for_week(session, "2026-W46", MADRID)] == [inside.id]


def test_summarize_groups_by_tag() -> None:
    signals = [
        Signal(id=1, source=Source.web, author="a", body="b", tags=["auth"]),
        Signal(id=2, source=Source.web, author="a", body="b", tags=["bug"]),
        Signal(id=3, source=Source.web, author="a", body="b", tags=[]),
    ]
    stats = summarize(signals)
    assert stats.total == 3
    assert {tag: [s.id for s in bucket] for tag, bucket in stats.by_tag.items()} == {
        "auth": [1],
        "bug": [2],
        "untagged": [3],
    }


def test_summarize_groups_by_priority() -> None:
    signals = [
        Signal(id=1, source=Source.web, author="a", body="b", priority=Priority.high),
        Signal(id=2, source=Source.web, author="a", body="b"),
        Signal(id=3, source=Source.web, author="a", body="b", priority=Priority.high),
    ]
    assert summarize(signals).by_priority == {
        Priority.high: 2,
        Priority.normal: 1,
        Priority.low: 0,
    }


def test_digest_counts_a_two_tag_signal_once() -> None:
    # The seeded bug: a signal with two tags is counted once per tag.
    signals = [
        Signal(id=1, source=Source.web, author="a", body="b", tags=["auth"]),
        Signal(id=2, source=Source.web, author="a", body="b", tags=["bug", "auth"]),
        Signal(id=3, source=Source.web, author="a", body="b", tags=["bug"]),
    ]
    assert summarize(signals).total == 3


def test_render_digest_lists_each_bucket() -> None:
    signals = [Signal(id=7, source=Source.email, author="a", body="Crash on\nupload", tags=["bug"])]
    assert render_digest("2026-W46", signals, MADRID) == (
        "# Inlet digest 2026-W46\n"
        "1 signal, 2026-11-09 to 2026-11-15 (Europe/Madrid)\n"
        "priority: high 0, normal 1, low 0\n"
        "\n"
        "## bug (1)\n"
        "- #7 [email, normal] Crash on upload\n"
    )


def test_build_digest_replaces_an_earlier_build(session: Session) -> None:
    add(session, datetime(2026, 11, 11, 12, 0, tzinfo=UTC))
    first = build_digest(session, "2026-W46", MADRID)
    add(session, datetime(2026, 11, 12, 12, 0, tzinfo=UTC))
    second = build_digest(session, "2026-W46", MADRID)
    assert second.id == first.id
    assert len(second.signal_ids) == 2


def test_digest_window(session: Session) -> None:
    # A signal from an hour ago is in this week's digest.
    recent = add(session, utcnow() - timedelta(hours=1))
    week = current_week(MADRID)
    assert recent.id in [s.id for s in signals_for_week(session, week, MADRID)]
