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
# Loki gives back at most this many lines, so "total" is exact up to this number.
FETCH_LIMIT = 1000
LOOKBACK = timedelta(hours=6)


class LogLine(TypedDict):
    time: str
    line: str


class QueryResult(TypedDict):
    name: str
    query: str
    lines: list[LogLine]
    showing: int
    total: int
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
            "limit": FETCH_LIMIT,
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
            "showing": 0,
            "total": 0,
            "note": f"query failed, no log lines: {error}",
        }

    total = len(lines)
    if total > MAX_LINES:
        return {
            "name": name,
            "query": query,
            "lines": lines[:MAX_LINES],
            "showing": MAX_LINES,
            "total": total,
            "note": f"showing {MAX_LINES} of {total} lines",
        }
    return {
        "name": name,
        "query": query,
        "lines": lines,
        "showing": total,
        "total": total,
        "note": "",
    }


def query_logs(
    service_id: str,
    data_dir: Path,
    now: datetime | None = None,
    loki_url: str | None = None,
) -> LogsBundle:
    """Run the fixed log queries of one service on Loki and return small results."""
    now = now or datetime.now(UTC)
    url = loki_url or os.environ.get("LOKI_URL", "http://localhost:3100")

    context = fetch_context(service_id, data_dir)
    results = []
    for entry in context["log_queries"]:
        results.append(_run_query(url, entry["name"], entry["query"], now))
    return {"service": service_id, "queries": results}
