"""Alembic runs this file for every command, for example `just migrate`."""

import asyncio

from alembic import context
from sqlalchemy import Connection

from zethus.db import open_db


def run_migrations(connection: Connection) -> None:
    context.configure(connection=connection)
    with context.begin_transaction():
        context.run_migrations()


async def main() -> None:
    engine = open_db()
    async with engine.begin() as conn:
        await conn.run_sync(run_migrations)
    await engine.dispose()


asyncio.run(main())
