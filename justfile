# One command per job. Run `just` alone to see the list.

setup:
    uv sync

run:
    uv run python -m zethus.app

serve host="127.0.0.1" port="8080":
    uv run uvicorn zethus.app:app --host {{host}} --port {{port}}

test:
    uv run python -m pytest

lint:
    uv run python -m ruff check src tests

typecheck:
    uv run python -m mypy

eval:
    @echo "eval set not ready yet: needs 10-20 incident fixtures (see docs/testing.md)"; exit 1

# Starts local Loki, then keeps adding sample log lines. Runs until Ctrl+C.
stream-logs:
    docker compose up -d
    uv run python local/stream_sample_logs.py

loki-stop:
    docker compose down
