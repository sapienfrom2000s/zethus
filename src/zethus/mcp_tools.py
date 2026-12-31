"""Tools from an MCP server. MCP is a standard way to use tools from another program."""

import json
import logging
import os
from typing import Any

from mcp import Client

log = logging.getLogger(__name__)

TIMEOUT_SECONDS = 20
MAX_CHARACTERS = 20_000


async def list_mcp_tools() -> list[dict[str, Any]]:
    """Return the read-only tools, in the format of the LLM. No server means no tools."""
    url = os.environ.get("MCP_URL")
    if not url:
        return []
    try:
        async with Client(url, read_timeout_seconds=TIMEOUT_SECONDS) as client:
            result = await client.list_tools()
    except Exception:
        log.exception("could not get the tools of the MCP server")
        return []

    tools = []
    for tool in result.tools:
        if tool.annotations is None or not tool.annotations.read_only_hint:
            continue
        function = {
            "name": tool.name,
            "description": tool.description or "",
            "parameters": tool.input_schema,
        }
        tools.append({"type": "function", "function": function})
    return tools


async def call_mcp_tool(name: str, arguments: str) -> str:
    """Return the result as JSON. A failed call returns an error, never raises."""
    try:
        values = json.loads(arguments)
        async with Client(os.environ["MCP_URL"], read_timeout_seconds=TIMEOUT_SECONDS) as client:
            result = await client.call_tool(name, values)
    except Exception as error:
        log.exception("the MCP tool %s failed", name)
        return json.dumps({"error": f"the tool failed: {error}"})

    text = ""
    for item in result.content:
        if item.type == "text":
            text += item.text
    if result.is_error:
        return json.dumps({"error": text})
    if len(text) > MAX_CHARACTERS:
        note = f"showing only the first {MAX_CHARACTERS} characters, ask for less data"
        return json.dumps({"result": text[:MAX_CHARACTERS], "note": note})
    return json.dumps({"result": text})
