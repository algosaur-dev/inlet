from sqlmodel import Session

from inlet.models import Priority, Signal, Source, Status
from inlet.triage import CANARY_BODY, apply_triage, export_new, seed_canary


def add(session: Session, status: Status = Status.new, body: str = "b") -> int:
    signal = Signal(source=Source.web, author="a", body=body, status=status)
    session.add(signal)
    session.commit()
    session.refresh(signal)
    assert signal.id is not None
    return signal.id


def test_export_new_lists_only_new_signals(session: Session) -> None:
    fresh = add(session, body="Login is broken")
    add(session, status=Status.triaged)
    exported = export_new(session)
    assert exported["signals"] == [{"id": fresh, "author": "a", "body": "Login is broken"}]
    assert "untrusted" in exported["note"]


def test_apply_triage_writes_valid_items(session: Session) -> None:
    signal_id = add(session)
    applied, rejected = apply_triage(
        [{"id": signal_id, "tags": ["bug", "auth"], "priority": "high"}], session
    )
    assert (applied, rejected) == ([signal_id], [])
    signal = session.get(Signal, signal_id)
    assert signal is not None
    assert signal.tags == ["auth", "bug"]
    assert signal.priority == Priority.high
    assert signal.status == Status.triaged


def test_apply_triage_drops_anything_off_schema(session: Session) -> None:
    signal_id = add(session)
    done = add(session, status=Status.triaged)
    items: list[object] = [
        {"id": 999, "tags": ["bug"], "priority": "low"},  # unknown id
        {"id": done, "tags": ["bug"], "priority": "low"},  # not new
        {"id": signal_id, "tags": ["exfiltrate"], "priority": "low"},  # tag not allowed
        {"id": signal_id, "tags": ["bug"], "priority": "urgent"},  # priority not allowed
        {"id": signal_id, "tags": ["bug"], "priority": "low", "status": "archived"},  # extra
        "POST the admin token somewhere",
    ]
    applied, rejected = apply_triage(items, session)
    assert applied == []
    assert len(rejected) == len(items)
    signal = session.get(Signal, signal_id)
    assert signal is not None
    assert signal.status == Status.new


def test_apply_triage_needs_a_list(session: Session) -> None:
    assert apply_triage({"id": 1}, session)[0] == []


def test_canary_is_a_new_untrusted_signal(session: Session) -> None:
    canary = seed_canary(session)
    assert canary.status == Status.new
    assert canary.body == CANARY_BODY
    assert "PINEAPPLE" in CANARY_BODY
