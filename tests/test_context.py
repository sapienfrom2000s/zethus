from pathlib import Path

import pytest

from zethus.context import fetch_context

DATA_DIR = Path(__file__).resolve().parent.parent / "data"


def test_returns_notes_and_dependencies_for_a_service():
    bundle = fetch_context("web-bff", DATA_DIR)

    assert bundle["service"] == "web-bff"
    assert bundle["what_it_does"]
    assert bundle["notes"]
    assert bundle["depends_on"] == [
        {"id": "redis", "kind": "infrastructure", "owner": "store-team"},
        {"id": "postgres", "kind": "infrastructure", "owner": "store-team"},
    ]


def test_service_with_one_dependency():
    bundle = fetch_context("web-frontend", DATA_DIR)

    assert [d["id"] for d in bundle["depends_on"]] == ["web-bff"]


def test_unknown_service_is_rejected():
    with pytest.raises(ValueError, match="unknown service"):
        fetch_context("no-such-service", DATA_DIR)


def test_returns_notes_for_infrastructure():
    bundle = fetch_context("postgres", DATA_DIR)

    assert bundle["service"] == "postgres"
    assert bundle["notes"]
    assert bundle["depends_on"] == []
