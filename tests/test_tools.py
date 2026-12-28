import asyncio
import json
import threading
from pathlib import Path
from typing import Any

import pytest

from test_queries import FakeLoki
from zethus.tools import run_tool

DATA_DIR = Path(__file__).resolve().parent.parent / "data"
WEB_BFF = '{"service": "web-bff"}'
LOG_QUERY = {
    "service": "web-bff",
    "start": "2026-12-17T11:00:00Z",
    "end": "2026-12-17T12:00:00Z",
    "grep": "timeout",
}


def run(name: str, arguments: str) -> dict[str, Any]:
    return json.loads(asyncio.run(run_tool(name, arguments, DATA_DIR)))


def test_get_service_context_returns_the_notes() -> None:
    result = run("get_service_context", WEB_BFF)

    assert result["service"] == "web-bff"
    assert result["notes"]


def test_query_logs_returns_the_log_lines(monkeypatch: pytest.MonkeyPatch) -> None:
    server = FakeLoki()
    threading.Thread(target=server.serve_forever, daemon=True).start()
    monkeypatch.setenv("LOKI_URL", server.url)
    try:
        result = run("query_logs", json.dumps(LOG_QUERY))
    finally:
        server.shutdown()
        server.server_close()

    assert result["service"] == "web-bff"
    assert result["queries"][0]["query"] == '{service="web-bff"} |= "timeout"'
    assert len(result["queries"][0]["lines"]) == 3
    assert server.last_window == ("1797505200000000000", "1797508800000000000")


def test_unknown_service_returns_an_error() -> None:
    result = run("get_service_context", '{"service": "no-such-service"}')

    assert result == {"error": "unknown service: no-such-service"}


def test_unknown_tool_returns_an_error() -> None:
    assert run("restart_service", WEB_BFF) == {"error": "unknown tool: restart_service"}


@pytest.mark.parametrize(
    ("arguments", "error"),
    [
        ("not json", "arguments are not valid JSON"),
        ("[]", "arguments must be a JSON object"),
        ("{}", "service is missing"),
        ('{"service": "web-bff", "query": "x"}', "unknown argument: query"),
        ('{"service": 5}', "service must be text"),
    ],
)
def test_bad_arguments_return_an_error(arguments: str, error: str) -> None:
    assert run("get_service_context", arguments) == {"error": error}


@pytest.mark.parametrize(
    ("change", "error"),
    [
        ({"service": "no-such-service"}, "unknown service: no-such-service"),
        ({"start": "yesterday"}, "not a time like 2026-12-28T09:00:00Z: yesterday"),
        ({"end": "2026-12-17T11:00:00Z"}, "start must be before end"),
        ({"end": "2026-12-17T10:00:00"}, "start must be before end"),
        ({"grep": 5}, "grep must be text"),
        ({"query": "x"}, "unknown argument: query"),
    ],
)
def test_wrong_log_query_returns_an_error(change: dict[str, object], error: str) -> None:
    assert run("query_logs", json.dumps({**LOG_QUERY, **change})) == {"error": error}
