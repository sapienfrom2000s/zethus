# One command per job. Run `just` alone to see the list.

setup:
    uv sync

run:
    uv run python -m zethus.app

serve host="127.0.0.1" port="8080":
    uv run uvicorn zethus.app:app --host {{host}} --port {{port}}

add-user email:
    uv run python scripts/add_user.py {{email}}

# Creates the tables, or changes them to the newest version.
migrate:
    uv run alembic upgrade head

# Copies the service notes and the graph from the files in data/ to the database.
load-context:
    uv run python scripts/load_context.py

# Saves the text of the file as the setup notes. The LLM gets them in the system prompt.
save-setup-notes file:
    uv run python scripts/save_setup_notes.py {{file}}

# Makes an empty migration file. Example: just new-migration 0002 "Add tenants"
new-migration number message:
    uv run alembic revision --rev-id {{number}} -m "{{message}}"

test:
    uv run python -m pytest

# ruff has no rule for file length, so awk checks that no file in src is over 200 lines.
lint:
    uv run python -m ruff check src tests checks migrations scripts
    uv run python checks/functions.py
    @awk 'FNR == 201 { print FILENAME ": more than 200 lines"; bad = 1 } END { exit bad }' $(find src -name '*.py')

typecheck:
    uv run python -m mypy

# Needs the LLM_ settings. Each run costs LLM calls.
# To hide the commits from the LLM: just eval no-git-history
eval mode="":
    uv run python scripts/run_evals.py {{mode}}

# Starts local Loki, then keeps adding sample log lines. Runs until Ctrl+C.
stream-logs:
    docker compose up -d loki
    uv run python local/stream_sample_logs.py

postgres:
    docker compose up -d postgres

loki-stop:
    docker compose rm --stop --force loki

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
