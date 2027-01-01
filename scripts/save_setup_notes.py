"""Save the text of a file as the setup notes. It replaces the old notes."""

import asyncio
import sys
from pathlib import Path

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncEngine

from zethus.db import open_db


async def save_setup_notes(notes: str, engine: AsyncEngine) -> None:
    async with engine.begin() as conn:
        await conn.execute(
            text(
                "INSERT INTO setup_notes (id, notes) VALUES (1, :notes)"
                " ON CONFLICT (id) DO UPDATE SET notes = excluded.notes"
            ),
            {"notes": notes},
        )


async def main() -> None:
    if len(sys.argv) != 2:
        sys.exit("usage: save_setup_notes.py FILE")
    notes = Path(sys.argv[1]).read_text()
    engine = open_db()
    await save_setup_notes(notes, engine)
    await engine.dispose()
    print("setup notes saved")


if __name__ == "__main__":
    asyncio.run(main())
