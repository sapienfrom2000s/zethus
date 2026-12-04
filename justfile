# One command per job. Run `just` alone to see the list.

setup:
    uv sync

run:
    uv run python -m zethus

# Start the webhook receiver on http://localhost:8080.
# Example: just run-receiver host=0.0.0.0 port=9090
run-receiver host="127.0.0.1" port="8080":
    uv run uvicorn zethus.receiver:app --host {{host}} --port {{port}}

test:
    uv run python -m pytest

lint:
    uv run python -m ruff check src tests

typecheck:
    uv run python -m mypy

eval:
    @echo "eval set not ready yet: needs 10-20 incident fixtures (see docs/testing.md)"; exit 1
