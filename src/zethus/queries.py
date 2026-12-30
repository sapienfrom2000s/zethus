import json
import os
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import TypedDict

import httpx
from sqlalchemy.ext.asyncio import AsyncEngine

from zethus.context import fetch_context

MAX_LINES = 50


@dataclass(frozen=True)
class LogQuery:
    service: str
    start: datetime
    end: datetime
    grep: str = ""


class LogLine(TypedDict):
    time: str
    line: str


class QueryResult(TypedDict):
    query: str
    lines: list[LogLine]
    note: str


class LogsBundle(TypedDict):
    service: str
    queries: list[QueryResult]


# to nanosecond
def _to_ns(time: datetime) -> int:
    return int(time.timestamp() * 1_000_000) * 1000


async def _ask_loki(url: str, loki_query: str, query: LogQuery) -> list[LogLine]:
    params: dict[str, str | int] = {
        "query": loki_query,
        "start": _to_ns(query.start),
        "end": _to_ns(query.end),
        "limit": MAX_LINES,
        "direction": "backward",
    }
    async with httpx.AsyncClient(timeout=10) as client:
        response = await client.get(f"{url}/loki/api/v1/query_range", params=params)
        if response.status_code == 400:
            raise ValueError(response.text)  # Loki says what is wrong with the query
        response.raise_for_status()
        body = response.json()

    lines: list[LogLine] = []
    for stream in body["data"]["result"]:
        for time_ns, line in stream["values"]:
            time = datetime.fromtimestamp(int(time_ns) / 1e9, UTC).isoformat()
            lines.append({"time": time, "line": line})
    return lines


async def _run_query(url: str, loki_query: str, query: LogQuery) -> QueryResult:
    try:
        lines = await _ask_loki(url, loki_query, query)
    except (httpx.HTTPError, ValueError, KeyError, TypeError) as error:
        return {
            "query": loki_query,
            "lines": [],
            "note": f"query failed, no log lines: {error}",
        }

    note = ""
    if len(lines) == MAX_LINES:
        note = f"showing the newest {MAX_LINES} lines, there may be more"
    return {"query": loki_query, "lines": lines, "note": note}


async def query_logs(
    query: LogQuery, engine: AsyncEngine, loki_url: str | None = None
) -> LogsBundle:
    url = loki_url or os.environ.get("LOKI_URL", "http://localhost:3100")

    context = await fetch_context(query.service, engine)
    service = context["service"]
    loki_query = '{service="' + service + '"}'
    if query.grep:
        # In Loki, |= means: give only the lines that have this text.
        loki_query += " |= " + json.dumps(query.grep, ensure_ascii=False)
    return {"service": service, "queries": [await _run_query(url, loki_query, query)]}
