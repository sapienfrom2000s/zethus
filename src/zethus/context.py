import json
from typing import TypedDict

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncEngine


class Dependency(TypedDict):
    id: str
    kind: str


class ContextBundle(TypedDict):
    service: str
    what_it_does: str
    notes: list[str]
    depends_on: list[Dependency]


async def fetch_context(service_name: str, engine: AsyncEngine) -> ContextBundle:
    async with engine.begin() as conn:
        result = await conn.execute(
            text(
                "SELECT services.id, services.what_it_does, service_notes.notes"
                " FROM services JOIN service_notes ON service_notes.service_id = services.id"
                " WHERE services.name = :name ORDER BY service_notes.id DESC LIMIT 1"
            ),
            {"name": service_name},
        )
        service = result.first()
        if service is None:
            raise ValueError(f"unknown service: {service_name}")
        rows = await conn.execute(
            text(
                "SELECT services.name, services.kind"
                " FROM dependencies JOIN services ON services.id = dependencies.depends_on_id"
                " WHERE dependencies.service_id = :id ORDER BY services.name"
            ),
            {"id": service.id},
        )
    dependencies: list[Dependency] = []
    for name, kind in rows:
        dependencies.append({"id": name, "kind": kind})
    return {
        "service": service_name,
        "what_it_does": service.what_it_does,
        "notes": json.loads(service.notes),
        "depends_on": dependencies,
    }
