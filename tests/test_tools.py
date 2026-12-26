import asyncio
import json
import threading
from pathlib import Path
from typing import Any

import pytest

from test_queries import NOW, FakeLoki
from zethus.tools import run_tool

DATA_DIR = Path(__file__).resolve().parent.parent / "data"
WEB_BFF = '{"service": "web-bff"}'


def run(name: str, arguments: str) -> dict[str, Any]:
    return json.loads(asyncio.run(run_tool(name, arguments, DATA_DIR, NOW)))


def test_get_service_context_returns_the_notes() -> None:
    result = run("get_service_context", WEB_BFF)

    assert result["service"] == "web-bff"
    assert result["notes"]


def test_query_logs_returns_the_log_lines(monkeypatch: pytest.MonkeyPatch) -> None:
    server = FakeLoki()
    threading.Thread(target=server.serve_forever, daemon=True).start()
    monkeypatch.setenv("LOKI_URL", server.url)
    try:
        result = run("query_logs", WEB_BFF)
    finally:
        server.shutdown()
        server.server_close()

    assert result["service"] == "web-bff"
    assert len(result["queries"][0]["lines"]) == 3


@pytest.mark.parametrize("name", ["get_service_context", "query_logs"])
def test_unknown_service_returns_an_error(name: str) -> None:
    result = run(name, '{"service": "no-such-service"}')

    assert result == {"error": "unknown service: no-such-service"}


def test_unknown_tool_returns_an_error() -> None:
    assert run("restart_service", WEB_BFF) == {"error": "unknown tool: restart_service"}


@pytest.mark.parametrize(
    ("arguments", "error"),
    [
        ("not json", "arguments are not valid JSON"),
        ("[]", 'arguments must have only "service"'),
        ("{}", 'arguments must have only "service"'),
        ('{"service": "web-bff", "query": "x"}', 'arguments must have only "service"'),
        ('{"service": 5}', '"service" must be text'),
    ],
)
def test_bad_arguments_return_an_error(arguments: str, error: str) -> None:
    assert run("query_logs", arguments) == {"error": error}
