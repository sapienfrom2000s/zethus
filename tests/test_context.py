import asyncio
import json
import shutil
from pathlib import Path

import pytest
from scripts.load_context import load_context
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncEngine

from test_webhook import rows
from zethus.context import ContextBundle, fetch_context

DATA_DIR = Path(__file__).resolve().parent.parent / "data"


def load(engine: AsyncEngine, data_dir: Path = DATA_DIR) -> None:
    asyncio.run(load_context(engine, data_dir))


def fetch(engine: AsyncEngine, name: str) -> ContextBundle:
    return asyncio.run(fetch_context(name, engine))


def test_returns_notes_and_dependencies_for_a_service(engine: AsyncEngine) -> None:
    bundle = fetch(engine, "web-bff")

    context = json.loads((DATA_DIR / "context" / "web-bff.json").read_text())
    assert bundle == {
        "service": "web-bff",
        "what_it_does": context["what_it_does"],
        "notes": context["notes"],
        "depends_on": [
            {"id": "postgres", "kind": "infrastructure"},
            {"id": "redis", "kind": "infrastructure"},
        ],
    }


def test_service_with_no_dependencies(engine: AsyncEngine) -> None:
    bundle = fetch(engine, "postgres")

    assert bundle["notes"]
    assert bundle["depends_on"] == []


def test_unknown_service_is_rejected(engine: AsyncEngine) -> None:
    with pytest.raises(ValueError, match="unknown service"):
        fetch(engine, "no-such-service")


def test_loading_the_same_files_again_changes_nothing(engine: AsyncEngine) -> None:
    before = rows(engine, "services"), rows(engine, "service_notes")

    load(engine)

    assert (rows(engine, "services"), rows(engine, "service_notes")) == before


def test_changed_files_are_used_and_old_notes_are_kept(engine: AsyncEngine, tmp_path: Path) -> None:
    data_dir = tmp_path / "data"
    shutil.copytree(DATA_DIR, data_dir)
    context = {"what_it_does": "New text.", "notes": ["New note."]}
    (data_dir / "context" / "web-bff.json").write_text(json.dumps(context))
    graph = json.loads((data_dir / "graph.json").read_text())
    for node in graph["nodes"]:
        if node["id"] == "web-bff":
            node["depends_on"] = ["redis"]
    (data_dir / "graph.json").write_text(json.dumps(graph))

    load(engine, data_dir)

    assert fetch(engine, "web-bff") == {
        "service": "web-bff",
        "what_it_does": "New text.",
        "notes": ["New note."],
        "depends_on": [{"id": "redis", "kind": "infrastructure"}],
    }
    assert count_notes(engine, "web-bff") == 2
    assert count_notes(engine, "redis") == 1


def count_notes(engine: AsyncEngine, name: str) -> int:
    return asyncio.run(count_notes_async(engine, name))


async def count_notes_async(engine: AsyncEngine, name: str) -> int:
    query = text(
        "SELECT count(*) FROM service_notes JOIN services ON services.id = service_id"
        " WHERE name = :name"
    )
    async with engine.begin() as conn:
        return (await conn.execute(query, {"name": name})).scalar_one()
