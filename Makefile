# One command per job. If a check is worth running, it is a make target.

PY ?= $(shell test -x .venv/bin/python && echo .venv/bin/python || echo python3)
PIP ?= $(PY) -m pip

.PHONY: setup run test lint typecheck eval

setup:
	$(PIP) install -e ".[dev]"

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
