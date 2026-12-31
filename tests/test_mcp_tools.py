import asyncio
import json
import socket
import threading
import time
from collections.abc import Iterator
from typing import Any

import pytest
import uvicorn
from mcp.server import MCPServer
from mcp.server.mcpserver.exceptions import ToolError
from mcp.types import ToolAnnotations
from sqlalchemy.ext.asyncio import AsyncEngine

from test_llm import GOOD_REPLY, ask, llm_env, start, stop, submit  # noqa: F401
from zethus.mcp_tools import MAX_CHARACTERS, call_mcp_tool, list_mcp_tools
from zethus.tools import TOOLS

fake = MCPServer("fake")


@fake.tool(annotations=ToolAnnotations(read_only_hint=True))
def pods_get(name: str) -> str:
    """Get one pod."""
    if name == "no-such-pod":
        raise ToolError("pod not found")
    if name == "big":
        return "x" * (MAX_CHARACTERS + 1)
    return f"{name} is waiting: ImagePullBackOff"


@fake.tool(annotations=ToolAnnotations(read_only_hint=False))
def pods_delete(name: str) -> str:
    """Delete one pod."""
    raise AssertionError("the LLM must not be able to call this")


@fake.tool()
def not_marked() -> str:
    """Does not say if it only reads."""
    raise AssertionError("the LLM must not be able to call this")


@pytest.fixture
def mcp_server(monkeypatch: pytest.MonkeyPatch) -> Iterator[None]:
    sock = socket.socket()
    sock.bind(("127.0.0.1", 0))
    app = fake.streamable_http_app(stateless_http=True)
    server = uvicorn.Server(uvicorn.Config(app, log_level="warning"))
    thread = threading.Thread(target=server.run, args=([sock],))
    thread.start()
    while not server.started:
        time.sleep(0.01)
    monkeypatch.setenv("MCP_URL", f"http://127.0.0.1:{sock.getsockname()[1]}/mcp")
    yield
    server.should_exit = True
    thread.join()


def call(name: str, arguments: str) -> dict[str, Any]:
    return json.loads(asyncio.run(call_mcp_tool(name, arguments)))


def mcp_call(name: str, arguments: dict[str, str]) -> dict[str, Any]:
    """An LLM message that calls one tool."""
    function = {"name": name, "arguments": json.dumps(arguments)}
    tool_call = {"id": "call_1", "type": "function", "function": function}
    return {"role": "assistant", "content": None, "tool_calls": [tool_call]}


def test_only_read_only_tools_are_listed(mcp_server: None) -> None:
    (tool,) = asyncio.run(list_mcp_tools())

    assert tool["type"] == "function"
    assert tool["function"]["name"] == "pods_get"
    assert tool["function"]["description"] == "Get one pod."
    assert tool["function"]["parameters"]["required"] == ["name"]


def test_no_server_means_no_tools(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("MCP_URL", raising=False)
    assert asyncio.run(list_mcp_tools()) == []


def test_server_that_does_not_answer_means_no_tools(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("MCP_URL", "http://127.0.0.1:1/mcp")
    assert asyncio.run(list_mcp_tools()) == []
    assert "the tool failed" in call("pods_get", '{"name": "web"}')["error"]


def test_call_returns_the_result(mcp_server: None) -> None:
    assert call("pods_get", '{"name": "web"}') == {"result": "web is waiting: ImagePullBackOff"}


def test_failed_call_returns_an_error(mcp_server: None) -> None:
    assert "pod not found" in call("pods_get", '{"name": "no-such-pod"}')["error"]
    assert "the tool failed" in call("pods_get", "not json")["error"]


def test_long_result_is_cut(mcp_server: None) -> None:
    result = call("pods_get", '{"name": "big"}')

    assert len(result["result"]) == MAX_CHARACTERS
    assert "ask for less data" in result["note"]


def test_llm_can_use_only_the_listed_tools(
    engine: AsyncEngine,
    llm_env: None,  # noqa: F811
    mcp_server: None,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    answers = [
        mcp_call("pods_get", {"name": "web"}),
        mcp_call("pods_delete", {"name": "web"}),
        submit(GOOD_REPLY),
    ]
    server = start(answers)
    monkeypatch.setenv("LLM_BASE_URL", server.url)
    try:
        result = ask(engine)
    finally:
        stop(server)

    assert result["reply"] == GOOD_REPLY
    sent = [tool["function"]["name"] for tool in server.requests[0]["body"]["tools"]]
    assert sent == [tool["function"]["name"] for tool in TOOLS] + ["pods_get"]
    messages = server.requests[2]["body"]["messages"]
    assert json.loads(messages[2]["content"]) == {"result": "web is waiting: ImagePullBackOff"}
    assert json.loads(messages[4]["content"]) == {"error": "unknown tool: pods_delete"}
