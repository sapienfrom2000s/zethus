import json
from datetime import UTC, datetime

from sqlalchemy.ext.asyncio import AsyncEngine

from zethus.context import fetch_context
from zethus.queries import LogQuery, query_logs
from zethus.source_code import get_commit, list_commits, list_files, read_file
from zethus.source_tools import SOURCE_TOOLS

SERVICE = {"type": "string", "description": "Service name, for example web-bff"}
TIME = {"type": "string", "description": "Time in UTC, for example 2026-12-28T09:00:00Z"}
GREP = {
    "type": "string",
    "description": "Get only lines with this exact text, for example log=error or timeout."
    " It is not a pattern. Leave it out to get all lines.",
}

SUBMIT_ANALYSIS: dict[str, object] = {
    "type": "function",
    "function": {
        "name": "submit_analysis",
        "description": "Give the final answer. This ends the analysis.",
        "parameters": {
            "type": "object",
            "properties": {
                "hypothesis": {"type": "string", "description": "The most likely cause"},
                "evidence": {
                    "type": "array",
                    "items": {"type": "string"},
                    "description": "Quotes of log lines or notes",
                },
                "confidence": {
                    "type": "integer",
                    "minimum": 1,
                    "maximum": 100,
                    "description": "1 is not sure, 100 is very sure",
                },
                "next_step": {
                    "type": "string",
                    "description": "What the on-call engineer should do next",
                },
            },
            "required": ["hypothesis", "evidence", "confidence", "next_step"],
            "additionalProperties": False,
        },
    },
}

TOOLS: list[dict[str, object]] = [
    SUBMIT_ANALYSIS,
    {
        "type": "function",
        "function": {
            "name": "get_service_context",
            "description": "Get the notes and the dependencies of one service.",
            "parameters": {
                "type": "object",
                "properties": {"service": SERVICE},
                "required": ["service"],
                "additionalProperties": False,
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "query_logs",
            "description": "Get the newest 50 log lines of one service between start and end."
            " To see older lines, call it again with an earlier end."
            " Error lines have log=error, warning lines log=warn, normal lines log=info.",
            "parameters": {
                "type": "object",
                "properties": {"service": SERVICE, "start": TIME, "end": TIME, "grep": GREP},
                "required": ["service", "start", "end"],
                "additionalProperties": False,
            },
        },
    },
    *SOURCE_TOOLS,
]


async def run_tool(name: str, arguments: str, engine: AsyncEngine) -> str:
    """Return the result as JSON. A bad request from the LLM returns an error, never raises."""
    try:
        result: object
        if name == "get_service_context":
            values = _read_arguments(arguments, required=["service"], optional=[])
            result = await fetch_context(values["service"], engine)
        elif name == "query_logs":
            result = await query_logs(_read_log_query(arguments), engine)
        else:
            result = await _run_source_tool(name, arguments, engine)
    except ValueError as error:
        return json.dumps({"error": str(error)})
    return json.dumps(result)


async def _run_source_tool(name: str, arguments: str, engine: AsyncEngine) -> object:
    if name == "list_files":
        values = _read_arguments(arguments, required=["service"], optional=[])
        return await list_files(values["service"], engine)
    if name == "read_file":
        values = _read_arguments(arguments, required=["service", "repo", "path"], optional=[])
        return await read_file(values["service"], values["repo"], values["path"], engine)
    if name == "list_commits":
        values = _read_arguments(arguments, required=["service"], optional=["before"])
        before = _read_time(values["before"]) if "before" in values else None
        return await list_commits(values["service"], before, engine)
    if name == "get_commit":
        values = _read_arguments(arguments, required=["service", "repo", "commit"], optional=[])
        return await get_commit(values["service"], values["repo"], values["commit"], engine)
    raise ValueError(f"unknown tool: {name}")


def _read_arguments(arguments: str, required: list[str], optional: list[str]) -> dict[str, str]:
    try:
        values = json.loads(arguments)
    except ValueError:
        raise ValueError("arguments are not valid JSON") from None
    if not isinstance(values, dict):
        raise ValueError("arguments must be a JSON object")
    for name in required:
        if name not in values:
            raise ValueError(f"{name} is missing")
    for name, value in values.items():
        if name not in required + optional:
            raise ValueError(f"unknown argument: {name}")
        if not isinstance(value, str):
            raise ValueError(f"{name} must be text")
    return values


def _read_log_query(arguments: str) -> LogQuery:
    values = _read_arguments(arguments, required=["service", "start", "end"], optional=["grep"])
    start = _read_time(values["start"])
    end = _read_time(values["end"])
    if start >= end:
        raise ValueError("start must be before end")
    return LogQuery(values["service"], start, end, values.get("grep", ""))


def _read_time(text: str) -> datetime:
    try:
        time = datetime.fromisoformat(text)
    except ValueError:
        raise ValueError(f"not a time like 2026-12-28T09:00:00Z: {text}") from None
    if time.tzinfo is None:
        time = time.replace(tzinfo=UTC)
    return time
