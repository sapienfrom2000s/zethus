import json
from datetime import datetime
from pathlib import Path

from zethus.context import fetch_context
from zethus.queries import query_logs

SERVICE_PARAMETER = {
    "type": "object",
    "properties": {
        "service": {"type": "string", "description": "Service name, for example web-bff"}
    },
    "required": ["service"],
    "additionalProperties": False,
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
            "parameters": SERVICE_PARAMETER,
        },
    },
    {
        "type": "function",
        "function": {
            "name": "query_logs",
            "description": "Get the recent error and warn log lines of one service.",
            "parameters": SERVICE_PARAMETER,
        },
    },
]


async def run_tool(name: str, arguments: str, data_dir: Path, now: datetime) -> str:
    """Return the result as JSON. A bad request from the LLM returns an error, never raises."""
    try:
        service = _read_service(arguments)
        result: object
        if name == "get_service_context":
            result = fetch_context(service, data_dir)
        elif name == "query_logs":
            result = await query_logs(service, data_dir, now)
        else:
            raise ValueError(f"unknown tool: {name}")
    except ValueError as error:
        return json.dumps({"error": str(error)})
    return json.dumps(result)


def _read_service(arguments: str) -> str:
    try:
        values = json.loads(arguments)
    except ValueError:
        raise ValueError("arguments are not valid JSON") from None
    if not isinstance(values, dict) or set(values) != {"service"}:
        raise ValueError('arguments must have only "service"')
    service = values["service"]
    if not isinstance(service, str):
        raise ValueError('"service" must be text')
    return service
