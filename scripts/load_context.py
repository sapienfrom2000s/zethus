"""Copy the service notes and the dependency graph from the JSON files to the database."""

import asyncio
import json
import os
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncConnection, AsyncEngine

from zethus.db import open_db


async def load_context(engine: AsyncEngine, data_dir: Path) -> None:
    nodes = json.loads((data_dir / "graph.json").read_text())["nodes"]
    async with engine.begin() as conn:
        ids = {}
        for node in nodes:
            context = json.loads((data_dir / "context" / f"{node['id']}.json").read_text())
            service_id = await _save_service(conn, node, context)
            await _save_notes(conn, service_id, json.dumps(context["notes"]))
            ids[node["id"]] = service_id

        for node in nodes:
            # Only this service: the other services can be from another folder.
            await conn.execute(
                text("DELETE FROM dependencies WHERE service_id = :id"), {"id": ids[node["id"]]}
            )
            for name in node.get("depends_on", []):
                await conn.execute(
                    text(
                        "INSERT INTO dependencies (service_id, depends_on_id)"
                        " VALUES (:service_id, :depends_on_id)"
                    ),
                    {"service_id": ids[node["id"]], "depends_on_id": ids[name]},
                )


async def _save_service(
    conn: AsyncConnection, node: dict[str, str], context: dict[str, Any]
) -> int:
    """Add the service, or update it when it is already there. Return its id."""
    query = """
        INSERT INTO services (name, kind, what_it_does, sources)
        VALUES (:name, :kind, :what_it_does, :sources)
        ON CONFLICT (name) DO UPDATE
        SET kind = :kind, what_it_does = :what_it_does, sources = :sources
        RETURNING id
    """
    values = {
        "name": node["id"],
        "kind": node["kind"],
        "what_it_does": context["what_it_does"],
        "sources": json.dumps(context.get("sources", [])),
    }
    result = await conn.execute(text(query), values)
    return int(result.scalar_one())


async def _save_notes(conn: AsyncConnection, service_id: int, notes: str) -> None:
    """Add a new version, only when the notes are not the same as the newest version."""
    result = await conn.execute(
        text("SELECT notes FROM service_notes WHERE service_id = :id ORDER BY id DESC LIMIT 1"),
        {"id": service_id},
    )
    if result.scalar() == notes:
        return
    await conn.execute(
        text(
            "INSERT INTO service_notes (service_id, notes, created_at)"
            " VALUES (:service_id, :notes, :now)"
        ),
        {"service_id": service_id, "notes": notes, "now": datetime.now(UTC).isoformat()},
    )


async def main() -> None:
    engine = open_db()
    await load_context(engine, Path(os.environ.get("ZETHUS_DATA_DIR", "data")))
    await engine.dispose()
    print("service context loaded")


if __name__ == "__main__":
    asyncio.run(main())
