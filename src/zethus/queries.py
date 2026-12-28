import os
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import TypedDict

import httpx

from zethus.context import fetch_context

MAX_LINES = 50


@dataclass(frozen=True)
class Window:
    start: datetime
    end: datetime


class LogLine(TypedDict):
    time: str
    line: str


class QueryResult(TypedDict):
    name: str
    query: str
    lines: list[LogLine]
    note: str


class LogsBundle(TypedDict):
    service: str
    queries: list[QueryResult]


# to nanosecond
def _to_ns(time: datetime) -> int:
    return int(time.timestamp() * 1_000_000) * 1000


async def _ask_loki(url: str, query: str, window: Window) -> list[LogLine]:
    params: dict[str, str | int] = {
        "query": query,
        "start": _to_ns(window.start),
        "end": _to_ns(window.end),
        "limit": MAX_LINES,
        "direction": "backward",
    }
    async with httpx.AsyncClient(timeout=10) as client:
        response = await client.get(f"{url}/loki/api/v1/query_range", params=params)
        response.raise_for_status()
        body = response.json()

    lines: list[LogLine] = []
    for stream in body["data"]["result"]:
        for time_ns, line in stream["values"]:
            time = datetime.fromtimestamp(int(time_ns) / 1e9, UTC).isoformat()
            lines.append({"time": time, "line": line})
    return lines


async def _run_query(url: str, name: str, query: str, window: Window) -> QueryResult:
    try:
        lines = await _ask_loki(url, query, window)
    except (httpx.HTTPError, ValueError, KeyError, TypeError) as error:
        return {
            "name": name,
            "query": query,
            "lines": [],
            "note": f"query failed, no log lines: {error}",
        }

    note = ""
    if len(lines) == MAX_LINES:
        note = f"showing the newest {MAX_LINES} lines, there may be more"
    return {"name": name, "query": query, "lines": lines, "note": note}


async def query_logs(
    service_id: str,
    data_dir: Path,
    window: Window,
    loki_url: str | None = None,
) -> LogsBundle:
    url = loki_url or os.environ.get("LOKI_URL", "http://localhost:3100")

    context = fetch_context(service_id, data_dir)
    selector = '{service="' + context["service"] + '"}'
    query = selector + ' |~ "log=(error|warn)"'
    results: list[QueryResult] = [await _run_query(url, "errors_and_warnings", query, window)]
    return {"service": context["service"], "queries": results}
