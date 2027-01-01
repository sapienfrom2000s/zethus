import asyncio

from scripts.save_setup_notes import save_setup_notes
from sqlalchemy.ext.asyncio import AsyncEngine

from zethus.system_prompt import INSTRUCTIONS, build_system_prompt, fetch_setup_notes


def test_only_the_instructions_when_there_are_no_notes(engine: AsyncEngine) -> None:
    notes = asyncio.run(fetch_setup_notes(engine))

    assert build_system_prompt(notes) == INSTRUCTIONS


def test_new_notes_replace_the_old_ones(engine: AsyncEngine) -> None:
    asyncio.run(save_setup_notes("old", engine))
    asyncio.run(save_setup_notes("new", engine))

    assert asyncio.run(fetch_setup_notes(engine)) == "new"
