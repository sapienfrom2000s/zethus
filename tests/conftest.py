import asyncio
import os
from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from scripts.load_context import load_context
from sqlalchemy.ext.asyncio import AsyncEngine, create_async_engine
from sqlalchemy.pool import NullPool

DATA_DIR = Path(__file__).resolve().parent.parent / "data"
ALEMBIC = Config(toml_file=Path(__file__).resolve().parent.parent / "pyproject.toml")


@pytest.fixture(params=["sqlite", "postgres"])
def engine(
    request: pytest.FixtureRequest, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> AsyncEngine:
    """A database with the sample services. Each test runs on SQLite and on Postgres."""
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
    engine = create_async_engine(url, poolclass=NullPool)
    asyncio.run(load_context(engine, DATA_DIR))
    return engine
