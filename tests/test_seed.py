from sqlmodel import Session, select

from inlet.digest import signals_for_week, summarize
from inlet.models import Signal
from inlet.seed import SAMPLE, SAMPLE_WEEK, seed
from inlet.settings import Settings


def test_seed_loads_the_sample_week_once(session: Session, settings: Settings) -> None:
    assert seed(session, settings.tz) == len(SAMPLE)
    assert seed(session, settings.tz) == 0
    assert len(session.exec(select(Signal)).all()) == len(SAMPLE)


def test_sample_week_has_every_tag_bucket(session: Session, settings: Settings) -> None:
    seed(session, settings.tz)
    stats = summarize(signals_for_week(session, SAMPLE_WEEK, settings.tz))
    assert set(stats.by_tag) == {"auth", "bug", "feature", "untagged"}
