# One command per job. If a check is worth running, it is a make target.

# uv makes the environment in .venv/ and installs packages from uv.lock.
# `uv run` also installs what is missing, so the other targets work without `make setup`.
PY ?= uv run python

.PHONY: setup run test lint typecheck eval

setup:
	uv sync

run:
	$(PY) -m zethus

test:
	$(PY) -m pytest

lint:
	$(PY) -m ruff check src tests

typecheck:
	$(PY) -m mypy

eval:
	@echo "eval set not ready yet: needs 10-20 incident fixtures (see docs/testing.md)"; exit 1
