import asyncio
import json
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any

import pytest
from sqlalchemy.ext.asyncio import AsyncEngine

from zethus.llm import (
    LAST_TURN,
    MAX_TURNS,
    NO_TOOL_CALL,
    WRONG_ANSWER,
    LLMResult,
    ask_llm,
    build_prompt,
    call_llm,
    check_reply,
)
from zethus.messages import Messages
from zethus.system_prompt import INSTRUCTIONS
from zethus.tools import SUBMIT_ANALYSIS, TOOLS

GOOD_REPLY = {
    "hypothesis": "Postgres is slow.",
    "evidence": ['log=error msg="database query timeout" db=postgres'],
    "confidence": 80,
    "next_step": "Check the last deploy of web-bff.",
}
ALERT = {"service": "web-bff", "alert_name": "HighErrorRate", "severity": "critical"}


class FakeLLM(ThreadingHTTPServer):
    """Stands in for the LLM. It answers with `answers`, one per request.

    An answer is the text, or the whole message when the test needs tool calls.
    """

    def __init__(self, answers: list[str | dict[str, Any]]) -> None:
        super().__init__(("127.0.0.1", 0), FakeLLMHandler)
        self.answers = answers
        self.requests: list[dict[str, Any]] = []

    @property
    def url(self) -> str:
        return f"http://127.0.0.1:{self.server_port}"


class FakeLLMHandler(BaseHTTPRequestHandler):
    def do_POST(self) -> None:
        server = self.server
        assert isinstance(server, FakeLLM)
        assert self.path == "/chat/completions"
        length = int(self.headers["Content-Length"])
        server.requests.append(
            {
                "authorization": self.headers.get("Authorization"),
                "headers": dict(self.headers),
                "body": json.loads(self.rfile.read(length)),
            }
        )
        answer = server.answers[len(server.requests) - 1]
        message = {"content": answer} if isinstance(answer, str) else answer
        body = {"choices": [{"message": message}]}
        raw = json.dumps(body).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)

    def log_message(self, format: str, *args: object) -> None:
        pass


def start(answers: list[str | dict[str, Any]]) -> FakeLLM:
    server = FakeLLM(answers)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return server


def stop(server: FakeLLM) -> None:
    server.shutdown()
    server.server_close()


class FakeMessages(Messages):
    """Keeps the messages in a list, not in a database."""

    def __init__(self) -> None:
        self.saved: list[tuple[int, dict[str, Any]]] = []

    async def add_message(self, turn: int, message: dict[str, Any]) -> None:
        self.saved.append((turn, message))


def ask(engine: AsyncEngine, context: object = None, messages: Messages | None = None) -> LLMResult:
    prompt = build_prompt(ALERT, context, {"queries": []})
    return asyncio.run(ask_llm(prompt, engine, messages or FakeMessages()))


def context_calls(*services: str) -> dict[str, Any]:
    """An LLM message that asks for the context of each service."""
    calls = []
    for service in services:
        arguments = json.dumps({"service": service})
        function = {"name": "get_service_context", "arguments": arguments}
        calls.append({"id": f"call_{service}", "type": "function", "function": function})
    return {"role": "assistant", "content": None, "tool_calls": calls}


def submit(answer: dict[str, Any]) -> dict[str, Any]:
    """An LLM message that gives `answer` as the final answer."""
    function = {"name": "submit_analysis", "arguments": json.dumps(answer)}
    call = {"id": "call_submit", "type": "function", "function": function}
    return {"role": "assistant", "content": None, "tool_calls": [call]}


@pytest.fixture
def llm_env(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("LLM_BASE_URL", "http://127.0.0.1:1")
    monkeypatch.setenv("LLM_API_KEY", "test-key")
    monkeypatch.setenv("LLM_MODEL", "test-model")


def test_sends_the_prompt_with_the_key_and_the_model(
    engine: AsyncEngine, llm_env: None, monkeypatch: pytest.MonkeyPatch
) -> None:
    server = start([submit(GOOD_REPLY)])
    monkeypatch.setenv("LLM_BASE_URL", server.url + "/")
    try:
        context = {"service": "web-bff", "notes": ["note one"]}
        result = ask(engine, context)
    finally:
        stop(server)

    assert result["error"] == ""
    assert result["reply"] == GOOD_REPLY
    (request,) = server.requests
    assert request["authorization"] == "Bearer test-key"
    assert request["headers"]["x-opencode-session"]
    assert request["body"]["model"] == "test-model"
    system, message = request["body"]["messages"]
    assert system == {"role": "system", "content": INSTRUCTIONS}
    assert message["role"] == "user"
    assert result["stop_reason"] == "answered"
    assert "note one" in message["content"]
    assert "HighErrorRate" in message["content"]


def test_sends_the_tools_and_returns_the_tool_calls(
    llm_env: None, monkeypatch: pytest.MonkeyPatch
) -> None:
    server = start([context_calls("web-bff")])
    monkeypatch.setenv("LLM_BASE_URL", server.url)
    try:
        message = asyncio.run(call_llm([{"role": "user", "content": "a prompt"}], TOOLS))
    finally:
        stop(server)

    assert message["text"] == ""
    assert message["tool_calls"] == [
        {
            "id": "call_web-bff",
            "name": "get_service_context",
            "arguments": '{"service": "web-bff"}',
        }
    ]
    (request,) = server.requests
    sent = [tool["function"]["name"] for tool in request["body"]["tools"]]
    assert sent == [
        "submit_analysis",
        "get_service_context",
        "query_logs",
        "list_files",
        "read_file",
        "list_commits",
        "get_commit",
    ]


def test_tool_results_go_back_to_the_llm_and_then_it_answers(
    engine: AsyncEngine, llm_env: None, monkeypatch: pytest.MonkeyPatch
) -> None:
    asks = context_calls("web-frontend", "no-such-service")
    server = start([asks, submit(GOOD_REPLY)])
    monkeypatch.setenv("LLM_BASE_URL", server.url)
    try:
        result = ask(engine)
    finally:
        stop(server)

    assert result["reply"] == GOOD_REPLY
    assert result["stop_reason"] == "answered"
    _, prompt, sent_back, good, bad = server.requests[1]["body"]["messages"]
    assert prompt["role"] == "user"
    assert sent_back == asks
    assert good["role"] == bad["role"] == "tool"
    assert good["tool_call_id"] == "call_web-frontend"
    assert json.loads(good["content"])["service"] == "web-frontend"
    assert bad["tool_call_id"] == "call_no-such-service"
    assert json.loads(bad["content"]) == {"error": "unknown service: no-such-service"}


def test_loop_stops_at_the_turn_limit(
    engine: AsyncEngine, llm_env: None, monkeypatch: pytest.MonkeyPatch
) -> None:
    server = start([context_calls("web-bff")] * (MAX_TURNS + 1))
    monkeypatch.setenv("LLM_BASE_URL", server.url)
    try:
        result = ask(engine)
    finally:
        stop(server)

    assert len(server.requests) == MAX_TURNS
    assert result["reply"] is None
    assert result["stop_reason"] == "turn_limit"
    assert result["error"] == f"no final answer in {MAX_TURNS} turns"


def test_last_turn_asks_for_the_final_answer(
    engine: AsyncEngine, llm_env: None, monkeypatch: pytest.MonkeyPatch
) -> None:
    server = start([context_calls("web-bff")] * (MAX_TURNS - 1) + [submit(GOOD_REPLY)])
    monkeypatch.setenv("LLM_BASE_URL", server.url)
    try:
        result = ask(engine)
    finally:
        stop(server)

    assert result["reply"] == GOOD_REPLY
    assert result["stop_reason"] == "answered"
    tools = [request["body"]["tools"] for request in server.requests]
    assert tools == [TOOLS] * (MAX_TURNS - 1) + [[SUBMIT_ANALYSIS]]
    last_message = server.requests[-1]["body"]["messages"][-1]
    assert last_message == {"role": "user", "content": LAST_TURN}


def test_answer_with_no_text_and_no_tool_call_is_an_error(
    llm_env: None, monkeypatch: pytest.MonkeyPatch
) -> None:
    server = start([{"content": None}])
    monkeypatch.setenv("LLM_BASE_URL", server.url)
    try:
        with pytest.raises(ValueError, match="no text and no tool call"):
            asyncio.run(call_llm([{"role": "user", "content": "a prompt"}], TOOLS))
    finally:
        stop(server)


def test_missing_setting_gives_an_error_and_no_call(
    engine: AsyncEngine, llm_env: None, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.delenv("LLM_API_KEY")

    result = ask(engine)

    assert result["reply"] is None
    assert result["error"] == "LLM call failed: LLM_API_KEY is not set"


def test_wrong_answer_is_sent_back(
    engine: AsyncEngine, llm_env: None, monkeypatch: pytest.MonkeyPatch
) -> None:
    wrong = submit(dict(GOOD_REPLY, confidence=500))
    server = start([wrong, submit(GOOD_REPLY)])
    monkeypatch.setenv("LLM_BASE_URL", server.url)
    try:
        result = ask(engine)
    finally:
        stop(server)

    assert result["reply"] == GOOD_REPLY
    _, _, sent_back, error = server.requests[1]["body"]["messages"]
    assert sent_back == wrong
    assert error["tool_call_id"] == "call_submit"
    assert json.loads(error["content"]) == {"error": WRONG_ANSWER}


def test_answer_as_text_is_not_accepted(
    engine: AsyncEngine, llm_env: None, monkeypatch: pytest.MonkeyPatch
) -> None:
    text = json.dumps(GOOD_REPLY)
    server = start([text, submit(GOOD_REPLY)])
    monkeypatch.setenv("LLM_BASE_URL", server.url)
    try:
        result = ask(engine)
    finally:
        stop(server)

    assert result["reply"] == GOOD_REPLY
    _, _, sent_back, reminder = server.requests[1]["body"]["messages"]
    assert sent_back == {"role": "assistant", "content": text}
    assert reminder == {"role": "user", "content": NO_TOOL_CALL}


def test_only_wrong_answers_fail_the_job(
    engine: AsyncEngine, llm_env: None, monkeypatch: pytest.MonkeyPatch
) -> None:
    server = start([submit({"hypothesis": "x"})] * MAX_TURNS)
    monkeypatch.setenv("LLM_BASE_URL", server.url)
    try:
        result = ask(engine)
    finally:
        stop(server)

    assert result["reply"] is None
    assert result["stop_reason"] == "turn_limit"


def test_saves_what_the_llm_saw_and_said(
    engine: AsyncEngine, llm_env: None, monkeypatch: pytest.MonkeyPatch
) -> None:
    fake_messages = FakeMessages()
    server = start([context_calls("web-bff", "web-frontend"), "just text", submit(GOOD_REPLY)])
    monkeypatch.setenv("LLM_BASE_URL", server.url)
    try:
        ask(engine, messages=fake_messages)
    finally:
        stop(server)

    saved = fake_messages.saved
    assert [(turn, message["role"]) for turn, message in saved] == [
        (1, "system"),
        (1, "user"),
        (1, "assistant"),
        (1, "tool"),
        (1, "tool"),
        (2, "assistant"),
        (2, "user"),
        (3, "assistant"),
    ]
    messages = [message for _, message in saved]
    assert server.requests[-1]["body"]["messages"] == messages[:-1]


def test_failed_calls_are_saved_but_not_sent(
    engine: AsyncEngine, llm_env: None, monkeypatch: pytest.MonkeyPatch
) -> None:
    fake_messages = FakeMessages()
    server = start([{"content": None}, submit(GOOD_REPLY)])
    monkeypatch.setenv("LLM_BASE_URL", server.url)
    try:
        ask(engine, messages=fake_messages)
    finally:
        stop(server)

    saved = [message for _, message in fake_messages.saved]
    assert [message["role"] for message in saved] == ["system", "user", "error", "assistant"]
    assert saved[2]["content"].startswith("LLM call failed")
    assert server.requests[1]["body"]["messages"] == saved[:2]


def test_unreachable_llm_fails_the_job(
    engine: AsyncEngine, llm_env: None, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("LLM_BASE_URL", "http://127.0.0.1:9")

    result = ask(engine)

    assert result["reply"] is None
    assert result["error"].startswith("LLM call failed")
    assert result["stop_reason"] == "error"


@pytest.mark.parametrize(
    "reply",
    [
        {"hypothesis": "x", "evidence": ["y"], "confidence": 0, "next_step": "z"},
        {"hypothesis": "x", "evidence": ["y"], "confidence": 101, "next_step": "z"},
        {"hypothesis": "x", "evidence": ["y"], "confidence": "80", "next_step": "z"},
        {"hypothesis": "x", "evidence": ["y"], "confidence": 80.5, "next_step": "z"},
        {"hypothesis": "x", "evidence": ["y"], "confidence": True, "next_step": "z"},
        {"hypothesis": "", "evidence": ["y"], "confidence": 80, "next_step": "z"},
        {"hypothesis": "x", "evidence": "y", "confidence": 80, "next_step": "z"},
        {"hypothesis": "x", "evidence": [1], "confidence": 80, "next_step": "z"},
        {"hypothesis": "x", "evidence": [], "confidence": 80},
        {"hypothesis": "x", "evidence": [], "confidence": 80, "next_step": "z", "extra": 1},
    ],
)
def test_wrong_shapes_are_rejected(reply: dict[str, Any]) -> None:
    assert check_reply(json.dumps(reply)) is None


def test_good_shape_is_accepted() -> None:
    assert check_reply(json.dumps(GOOD_REPLY)) == GOOD_REPLY


def test_confidence_1_and_100_are_accepted() -> None:
    for confidence in (1, 100):
        reply = dict(GOOD_REPLY, confidence=confidence)
        assert check_reply(json.dumps(reply)) == reply


def test_prompt_holds_the_input() -> None:
    prompt = build_prompt(ALERT, {"notes": ["note one"]}, {"queries": [{"lines": ["a line"]}]})

    assert '"alert"' in prompt
    assert "note one" in prompt
    assert "a line" in prompt
