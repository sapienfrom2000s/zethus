import json
from datetime import UTC, datetime
from pathlib import Path

from zethus.context import fetch_context
from zethus.queries import Window, query_logs

SERVICE = {"type": "string", "description": "Service name, for example web-bff"}
TIME = {"type": "string", "description": "Time in UTC, for example 2026-12-28T09:00:00Z"}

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
                "properties": {"service": SERVICE, "start": TIME, "end": TIME},
                "required": ["service", "start", "end"],
                "additionalProperties": False,
            },
        },
    },
]


async def run_tool(name: str, arguments: str, data_dir: Path) -> str:
    """Return the result as JSON. A bad request from the LLM returns an error, never raises."""
    try:
        result: object
        if name == "get_service_context":
            values = _read_arguments(arguments, ["service"])
            result = fetch_context(values["service"], data_dir)
        elif name == "query_logs":
            values = _read_arguments(arguments, ["service", "start", "end"])
            window = _read_window(values["start"], values["end"])
            result = await query_logs(values["service"], data_dir, window)
        else:
            raise ValueError(f"unknown tool: {name}")
    except ValueError as error:
        return json.dumps({"error": str(error)})
    return json.dumps(result)


def _read_arguments(arguments: str, names: list[str]) -> dict[str, str]:
    try:
        values = json.loads(arguments)
    except ValueError:
        raise ValueError("arguments are not valid JSON") from None
    if not isinstance(values, dict) or set(values) != set(names):
        raise ValueError("arguments must be exactly: " + ", ".join(names))
    for name in names:
        if not isinstance(values[name], str):
            raise ValueError(f"{name} must be text")
    return values


def _read_window(start: str, end: str) -> Window:
    window = Window(_read_time(start), _read_time(end))
    if window.start >= window.end:
        raise ValueError("start must be before end")
    return window


def _read_time(text: str) -> datetime:
    try:
        time = datetime.fromisoformat(text)
    except ValueError:
        raise ValueError(f"not a time like 2026-12-28T09:00:00Z: {text}") from None
    if time.tzinfo is None:
        time = time.replace(tzinfo=UTC)
    return time
