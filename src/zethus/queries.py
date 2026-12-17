import json
import os
import urllib.error
import urllib.parse
import urllib.request
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import TypedDict

from zethus.context import fetch_context

MAX_LINES = 50
LOOKBACK = timedelta(hours=6)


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


def _ask_loki(url: str, query: str, now: datetime) -> list[LogLine]:
    params = urllib.parse.urlencode(
        {
            "query": query,
            "start": int((now - LOOKBACK).timestamp()) * 1_000_000_000,
            "end": int(now.timestamp()) * 1_000_000_000,
            "limit": MAX_LINES,
            "direction": "backward",
        }
    )
    request = urllib.request.Request(f"{url}/loki/api/v1/query_range?{params}")
    with urllib.request.urlopen(request, timeout=10) as response:
        body = json.loads(response.read())

    lines: list[LogLine] = []
    for stream in body["data"]["result"]:
        for time_ns, line in stream["values"]:
            time = datetime.fromtimestamp(int(time_ns) / 1e9, UTC).isoformat()
            lines.append({"time": time, "line": line})
    return lines


def _run_query(url: str, name: str, query: str, now: datetime) -> QueryResult:
    try:
        lines = _ask_loki(url, query, now)
    except (urllib.error.URLError, OSError, ValueError, KeyError, TypeError) as error:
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


def query_logs(
    service_id: str,
    data_dir: Path,
    now: datetime | None = None,
    loki_url: str | None = None,
) -> LogsBundle:
    """Ask Loki for the newest error and warn lines of one service."""
    now = now or datetime.now(UTC)
    url = loki_url or os.environ.get("LOKI_URL", "http://localhost:3100")

    context = fetch_context(service_id, data_dir)
    # Only two things are checked: the service name and the word "error" or "warn"
    # somewhere in the line. Nothing else about the line format matters.
    selector = '{service="' + context["service"] + '"}'
    results: list[QueryResult] = []
    results.append(_run_query(url, "errors", selector + ' |~ "error"', now))
    results.append(_run_query(url, "warnings", selector + ' |~ "warn"', now))
    return {"service": context["service"], "queries": results}
