"""The weekly digest: which signals fall in an ISO week, and how they roll up.

Weeks run Monday 00:00 to the next Monday 00:00 in local time (`INLET_TIMEZONE`).
Timestamps are stored in UTC, so the window is converted before querying.
Spec: docs/specs/digest.md. Run it with `just digest` (or `just digest --week 2026-W46`).
"""

from __future__ import annotations

import argparse
import re
import sys
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from zoneinfo import ZoneInfo

from sqlmodel import Session, col, select

from inlet import webhook
from inlet.db import default_engine
from inlet.models import Digest, Priority, Signal, Status
from inlet.settings import MissingSetting, get_settings

WEEK_RE = re.compile(r"^(\d{4})-W(\d{2})$")
UNTAGGED = "untagged"


def parse_week(week: str) -> tuple[int, int]:
    match = WEEK_RE.match(week)
    if not match:
        raise ValueError(f"not an ISO week: {week!r} (expected e.g. 2026-W46)")
    year, number = int(match[1]), int(match[2])
    datetime.fromisocalendar(year, number, 1)  # raises ValueError for W54 and friends
    return year, number


def week_bounds(week: str, tz: ZoneInfo) -> tuple[datetime, datetime]:
    """The week's [start, end) in UTC, for comparing with stored timestamps."""
    year, number = parse_week(week)
    start = datetime.fromisocalendar(year, number, 1).replace(tzinfo=tz)
    end = start + timedelta(days=7)  # wall-clock arithmetic: still Monday 00:00 across DST
    return start.astimezone(UTC), end.astimezone(UTC)


def current_week(tz: ZoneInfo | None = None) -> str:
    year, number, _ = datetime.now(tz or get_settings().tz).isocalendar()
    return f"{year}-W{number:02d}"


def signals_for_week(session: Session, week: str, tz: ZoneInfo) -> list[Signal]:
    """Signals created in the week, oldest first. Archived signals are left out."""
    start, end = week_bounds(week, tz)
    stmt = (
        select(Signal)
        .where(col(Signal.created_at) >= start)
        .where(col(Signal.created_at) < end)
        .where(Signal.status != Status.archived)
        .order_by(col(Signal.created_at), col(Signal.id))
    )
    return list(session.exec(stmt).all())


@dataclass(frozen=True)
class DigestStats:
    total: int
    by_tag: dict[str, list[Signal]]
    by_priority: dict[Priority, int]


def summarize(signals: Sequence[Signal]) -> DigestStats:
    by_tag: dict[str, list[Signal]] = {}
    for signal in signals:
        for tag in signal.tags or [UNTAGGED]:
            by_tag.setdefault(tag, []).append(signal)
    by_priority = {p: sum(1 for s in signals if s.priority == p) for p in reversed(Priority)}
    # Count signals, not tag buckets: a signal with two tags sits in two buckets.
    return DigestStats(
        total=len(signals), by_tag=dict(sorted(by_tag.items())), by_priority=by_priority
    )


def render_digest(week: str, signals: Sequence[Signal], tz: ZoneInfo) -> str:
    year, number = parse_week(week)
    monday = datetime.fromisocalendar(year, number, 1).date()
    stats = summarize(signals)
    noun = "signal" if stats.total == 1 else "signals"
    lines = [
        f"# Inlet digest {week}",
        f"{stats.total} {noun}, {monday} to {monday + timedelta(days=6)} ({tz.key})",
        "priority: " + ", ".join(f"{p} {n}" for p, n in stats.by_priority.items()),
    ]
    for tag, bucket in stats.by_tag.items():
        lines += ["", f"## {tag} ({len(bucket)})"]
        lines += [f"- #{s.id} [{s.source}, {s.priority}] {_one_line(s.body)}" for s in bucket]
    return "\n".join(lines) + "\n"


def _one_line(text: str, width: int = 80) -> str:
    flat = " ".join(text.split())
    return flat if len(flat) <= width else flat[: width - 1] + "…"


def build_digest(session: Session, week: str, tz: ZoneInfo) -> Digest:
    """Build the week's digest and store it, replacing an earlier build of the same week."""
    signals = signals_for_week(session, week, tz)
    digest = session.exec(select(Digest).where(Digest.week == week)).first() or Digest(
        week=week, summary=""
    )
    digest.summary = render_digest(week, signals, tz)
    digest.signal_ids = [s.id for s in signals if s.id is not None]
    session.add(digest)
    session.commit()
    session.refresh(digest)
    return digest


def render(week: str) -> str:
    """The week's digest as Markdown, from the configured database (nothing is stored)."""
    tz = get_settings().tz
    with Session(default_engine()) as session:
        return render_digest(week, signals_for_week(session, week, tz), tz)


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="just digest", description=__doc__.splitlines()[0])
    parser.add_argument("--week", help="ISO week, e.g. 2026-W46 (default: this week)")
    args = parser.parse_args(argv)
    settings = get_settings()
    try:
        settings.require("webhook_token", "digest_webhook_url")
        week = args.week or current_week(settings.tz)
        parse_week(week)
    except (MissingSetting, ValueError) as err:
        print(f"inlet: {err}", file=sys.stderr)
        return 1
    with Session(default_engine()) as session:
        digest = build_digest(session, week, settings.tz)
    print(digest.summary, end="")
    try:
        print(webhook.post_digest(digest.summary, settings))
    except webhook.WebhookError as err:
        print(f"inlet: {err}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
