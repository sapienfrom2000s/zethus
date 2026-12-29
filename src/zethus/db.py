import os

from sqlalchemy.ext.asyncio import AsyncEngine, create_async_engine


def open_db() -> AsyncEngine:
    """Use Postgres when ZETHUS_DATABASE_URL is set, and the SQLite file when it is not."""
    url = os.environ.get("ZETHUS_DATABASE_URL")
    if not url:
        url = "sqlite+aiosqlite:///" + os.environ.get("ZETHUS_DB_PATH", "zethus.sqlite3")
    return create_async_engine(url)
