import os
from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy.ext.asyncio import AsyncEngine, create_async_engine
from sqlalchemy.pool import NullPool

ALEMBIC = Config(toml_file=Path(__file__).resolve().parent.parent / "pyproject.toml")


@pytest.fixture(params=["sqlite", "postgres"])
def engine(
    request: pytest.FixtureRequest, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> AsyncEngine:
    """An empty database. A test that uses it runs once on SQLite and once on Postgres."""
    url = f"sqlite+aiosqlite:///{tmp_path}/test.sqlite3"
    if request.param == "postgres":
        url = os.environ.get("ZETHUS_TEST_DATABASE_URL", "")
        if not url:
            pytest.skip("ZETHUS_TEST_DATABASE_URL is not set")
    monkeypatch.setenv("ZETHUS_DATABASE_URL", url)
    # TODO: this runs all migrations before every database test, so the tests get slower
    # with each new migration. Create the tables once, and only delete the data after each test.
    command.upgrade(ALEMBIC, "head")
    command.downgrade(ALEMBIC, "base")
    command.upgrade(ALEMBIC, "head")
    # Each asyncio.run has its own event loop, and a connection cannot move to another one.
    return create_async_engine(url, poolclass=NullPool)
