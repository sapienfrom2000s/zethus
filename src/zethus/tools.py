SERVICE_PARAMETER = {
    "type": "object",
    "properties": {
        "service": {"type": "string", "description": "Service name, for example web-bff"}
    },
    "required": ["service"],
    "additionalProperties": False,
}

TOOLS: list[dict[str, object]] = [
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
