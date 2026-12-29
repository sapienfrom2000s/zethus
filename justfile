# One command per job. Run `just` alone to see the list.

setup:
    uv sync

run:
    uv run python -m zethus.app

serve host="127.0.0.1" port="8080":
    uv run uvicorn zethus.app:app --host {{host}} --port {{port}}

add-user email:
    uv run python -m zethus.add_user {{email}}

test:
    uv run python -m pytest

# ruff has no rule for file length, so awk checks that no file in src is over 200 lines.
lint:
    uv run python -m ruff check src tests checks
    uv run python checks/functions.py
    @awk 'FNR == 201 { print FILENAME ": more than 200 lines"; bad = 1 } END { exit bad }' $(find src -name '*.py')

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

# Unless we point git to .githooks, the pre-commit hook will not run when you commit.
web-setup:
    cd web && npm ci
    git config core.hooksPath .githooks

web:
    cd web && npm run dev

web-format:
    cd web && npm run format

web-check:
    cd web && npm run format:check && npm run lint && npm run typecheck && npm test

web-test-browser:
    cd web && npm run test:browser
