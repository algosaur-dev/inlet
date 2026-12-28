from pathlib import Path

from sqlalchemy import create_engine, inspect
from sqlmodel import SQLModel

from inlet.seed import migrate


def test_migrations_match_the_models(tmp_path: Path) -> None:
    """`alembic upgrade head` must produce every table and column the models declare."""
    url = f"sqlite:///{tmp_path / 'migrated.db'}"
    migrate(url)
    db = inspect(create_engine(url))
    for table in SQLModel.metadata.sorted_tables:
        migrated = {c["name"] for c in db.get_columns(table.name)}
        assert migrated == {c.name for c in table.columns}, table.name
