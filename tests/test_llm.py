import asyncio
import json
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any

import pytest

from zethus.llm import MAX_ATTEMPTS, ask_llm, build_prompt, call_llm, check_reply
from zethus.tools import TOOLS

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


@pytest.fixture
def llm_env(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("LLM_BASE_URL", "http://127.0.0.1:1")
    monkeypatch.setenv("LLM_API_KEY", "test-key")
    monkeypatch.setenv("LLM_MODEL", "test-model")


def test_sends_the_prompt_with_the_key_and_the_model(
    llm_env: None, monkeypatch: pytest.MonkeyPatch
) -> None:
    server = start([json.dumps(GOOD_REPLY)])
    monkeypatch.setenv("LLM_BASE_URL", server.url + "/")
    try:
        context = {"service": "web-bff", "notes": ["note one"]}
        result = asyncio.run(ask_llm(ALERT, context, {"queries": []}))
    finally:
        stop(server)

    assert result["error"] == ""
    assert result["reply"] == GOOD_REPLY
    (request,) = server.requests
    assert request["authorization"] == "Bearer test-key"
    assert request["headers"]["x-opencode-session"]
    assert request["body"]["model"] == "test-model"
    assert request["body"]["messages"] == [{"role": "user", "content": result["prompt"]}]
    assert "tools" not in request["body"]
    assert "note one" in result["prompt"]
    assert "HighErrorRate" in result["prompt"]


def test_sends_the_tools_and_returns_the_tool_calls(
    llm_env: None, monkeypatch: pytest.MonkeyPatch
) -> None:
    function = {"name": "query_logs", "arguments": '{"service": "postgres"}'}
    tool_call = {"id": "call_1", "type": "function", "function": function}
    server = start([{"content": None, "tool_calls": [tool_call]}])
    monkeypatch.setenv("LLM_BASE_URL", server.url)
    try:
        message = asyncio.run(call_llm("a prompt", TOOLS))
    finally:
        stop(server)

    assert message == {"text": "", "tool_calls": [{"id": "call_1", **function}]}
    (request,) = server.requests
    sent = [tool["function"]["name"] for tool in request["body"]["tools"]]
    assert sent == ["get_service_context", "query_logs"]


def test_answer_with_no_text_and_no_tool_call_is_an_error(
    llm_env: None, monkeypatch: pytest.MonkeyPatch
) -> None:
    server = start([{"content": None}])
    monkeypatch.setenv("LLM_BASE_URL", server.url)
    try:
        with pytest.raises(ValueError, match="no text and no tool call"):
            asyncio.run(call_llm("a prompt", TOOLS))
    finally:
        stop(server)


def test_missing_setting_gives_an_error_and_no_call(
    llm_env: None, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.delenv("LLM_API_KEY")

    result = asyncio.run(ask_llm(ALERT, {}, {}))

    assert result["reply"] is None
    assert result["error"] == "LLM call failed: LLM_API_KEY is not set"
    assert result["responses"] == []


def test_bad_answer_is_tried_again(llm_env: None, monkeypatch: pytest.MonkeyPatch) -> None:
    server = start(["I am not JSON", json.dumps(GOOD_REPLY)])
    monkeypatch.setenv("LLM_BASE_URL", server.url)
    try:
        result = asyncio.run(ask_llm(ALERT, {}, {}))
    finally:
        stop(server)

    assert result["reply"] == GOOD_REPLY
    assert result["responses"] == ["I am not JSON", json.dumps(GOOD_REPLY)]


def test_two_bad_answers_fail_the_job(llm_env: None, monkeypatch: pytest.MonkeyPatch) -> None:
    server = start(["not json", "not json either"])
    monkeypatch.setenv("LLM_BASE_URL", server.url)
    try:
        result = asyncio.run(ask_llm(ALERT, {}, {}))
    finally:
        stop(server)

    assert result["reply"] is None
    assert result["error"] == "LLM answer does not have the fixed shape"
    assert len(result["responses"]) == MAX_ATTEMPTS


def test_unreachable_llm_fails_the_job(llm_env: None, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("LLM_BASE_URL", "http://127.0.0.1:9")

    result = asyncio.run(ask_llm(ALERT, {}, {}))

    assert result["reply"] is None
    assert result["error"].startswith("LLM call failed")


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


def test_prompt_holds_the_instructions_and_the_input() -> None:
    prompt = build_prompt(ALERT, {"notes": ["note one"]}, {"queries": [{"lines": ["a line"]}]})

    assert prompt.startswith("You help the on-call engineer")
    assert '"alert"' in prompt
    assert "note one" in prompt
    assert "a line" in prompt
