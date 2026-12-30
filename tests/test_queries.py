import asyncio
import json
import threading
from datetime import UTC, datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse

import pytest
from sqlalchemy.ext.asyncio import AsyncEngine

from zethus.queries import LogQuery, LogsBundle, query_logs

NOW = datetime(2026, 12, 17, 12, 0, tzinfo=UTC)
START = datetime(2026, 12, 17, 11, 30, 0, 250_000, tzinfo=UTC)


class FakeLoki(ThreadingHTTPServer):
    line_count = 3
    error = ""  # when set, every query gets a 400 answer with this text
    last_limit = ""
    last_window = ("", "")

    def __init__(self) -> None:
        super().__init__(("127.0.0.1", 0), FakeLokiHandler)

    @property
    def url(self) -> str:
        return f"http://127.0.0.1:{self.server_port}"


class FakeLokiHandler(BaseHTTPRequestHandler):
    def do_GET(self) -> None:
        parsed = urlparse(self.path)
        assert parsed.path == "/loki/api/v1/query_range"
        params = parse_qs(parsed.query)
        query = params["query"][0]
        self.server.last_limit = params["limit"][0]
        self.server.last_window = (params["start"][0], params["end"][0])
        if self.server.error:
            self.answer(400, self.server.error.encode())
            return

        first_ns = int(NOW.timestamp()) * 1_000_000_000 - 60 * 1_000_000_000
        limit = int(params["limit"][0])
        values = []
        for i in range(min(self.server.line_count, limit)):
            values.append([str(first_ns + i * 1_000_000_000), f"line {i} for {query}"])
        body = {"data": {"result": [{"stream": {"service": "web-bff"}, "values": values}]}}
        self.answer(200, json.dumps(body).encode())

    def answer(self, status: int, raw: bytes) -> None:
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)

    def log_message(self, format: str, *args: object) -> None:
        pass


@pytest.fixture
def loki() -> FakeLoki:
    server = FakeLoki()
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    yield server
    server.shutdown()
    server.server_close()


def ask(engine: AsyncEngine, loki_url: str, service: str = "web-bff", grep: str = "") -> LogsBundle:
    return asyncio.run(query_logs(LogQuery(service, START, NOW, grep), engine, loki_url))


def test_asks_for_all_lines_of_the_service(engine: AsyncEngine, loki: FakeLoki) -> None:
    bundle = ask(engine, loki.url)

    assert bundle["service"] == "web-bff"
    assert len(bundle["queries"]) == 1
    result = bundle["queries"][0]
    assert result["query"] == '{service="web-bff"}'
    assert len(result["lines"]) == 3
    assert result["note"] == ""


def test_asks_only_for_lines_with_the_grep_text(engine: AsyncEngine, loki: FakeLoki) -> None:
    result = ask(engine, loki.url, grep="log=error")["queries"][0]

    assert result["query"] == '{service="web-bff"} |= "log=error"'


def test_quotes_in_the_grep_text_cannot_change_the_service(
    engine: AsyncEngine, loki: FakeLoki
) -> None:
    result = ask(engine, loki.url, grep='x"} or {service="postgres')["queries"][0]

    assert result["query"] == r'{service="web-bff"} |= "x\"} or {service=\"postgres"'


def test_sends_the_window_to_loki(engine: AsyncEngine, loki: FakeLoki) -> None:
    ask(engine, loki.url)

    assert loki.last_window == ("1797507000250000000", "1797508800000000000")


def test_line_shape(engine: AsyncEngine, loki: FakeLoki) -> None:
    bundle = ask(engine, loki.url)

    line = bundle["queries"][0]["lines"][0]
    assert set(line) == {"time", "line"}
    assert line["line"].startswith("line 0 for ")


def test_uses_the_service_name_in_the_query(engine: AsyncEngine, loki: FakeLoki) -> None:
    bundle = ask(engine, loki.url, service="web-frontend")

    assert bundle["service"] == "web-frontend"
    assert bundle["queries"][0]["query"] == '{service="web-frontend"}'


def test_asks_for_the_logs_of_infrastructure(engine: AsyncEngine, loki: FakeLoki) -> None:
    bundle = ask(engine, loki.url, service="postgres")

    assert bundle["service"] == "postgres"
    assert bundle["queries"][0]["query"] == '{service="postgres"}'
    assert len(bundle["queries"][0]["lines"]) == 3


def test_asks_loki_for_50_lines_only(engine: AsyncEngine, loki: FakeLoki) -> None:
    loki.line_count = 500

    result = ask(engine, loki.url)["queries"][0]

    assert loki.last_limit == "50"
    assert len(result["lines"]) == 50
    assert result["note"] == "showing the newest 50 lines, there may be more"


def test_exactly_50_lines_gives_the_same_note(engine: AsyncEngine, loki: FakeLoki) -> None:
    loki.line_count = 50

    result = ask(engine, loki.url)["queries"][0]

    assert result["note"] == "showing the newest 50 lines, there may be more"


def test_unknown_service_is_rejected(engine: AsyncEngine, loki: FakeLoki) -> None:
    with pytest.raises(ValueError, match="unknown service"):
        ask(engine, loki.url, service="no-such-service")


def test_query_that_loki_rejects_gives_the_reason_in_the_note(
    engine: AsyncEngine, loki: FakeLoki
) -> None:
    loki.error = "parse error"

    result = ask(engine, loki.url)["queries"][0]

    assert result["lines"] == []
    assert result["note"] == "query failed, no log lines: parse error"


def test_loki_down_gives_an_empty_result_with_a_note(engine: AsyncEngine) -> None:
    bundle = ask(engine, "http://127.0.0.1:9")

    for result in bundle["queries"]:
        assert result["lines"] == []
        assert result["note"].startswith("query failed")
