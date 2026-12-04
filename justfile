# One command per job. Run `just` alone to see the list.

setup:
    uv sync

run:
    uv run python -m zethus

test:
    uv run python -m pytest

lint:
    uv run python -m ruff check src tests

typecheck:
    uv run python -m mypy

eval:
    @echo "eval set not ready yet: needs 10-20 incident fixtures (see docs/testing.md)"; exit 1
