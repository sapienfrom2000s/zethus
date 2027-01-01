"""From the webhook to the saved job, with a fake LLM and a fake Loki."""

import asyncio
import json
import threading
from typing import Any

import pytest
from sqlalchemy.ext.asyncio import AsyncEngine

from test_llm import GOOD_REPLY, FakeLLM, context_calls, start, stop, submit
from test_queries import FakeLoki
from test_webhook import make_app, payload, post_and_wait, rows
from zethus.llm import MAX_FAILURES, MAX_TURNS


@pytest.fixture
def loki(monkeypatch: pytest.MonkeyPatch) -> FakeLoki:
    server = FakeLoki()
    threading.Thread(target=server.serve_forever, daemon=True).start()
    monkeypatch.setenv("LOKI_URL", server.url)
    yield server
    server.shutdown()
    server.server_close()


def run_job(
    engine: AsyncEngine, monkeypatch: pytest.MonkeyPatch, answers: list[str | dict[str, Any]]
) -> FakeLLM:
    llm = start(answers)
    monkeypatch.setenv("LLM_BASE_URL", llm.url)
    monkeypatch.setenv("LLM_API_KEY", "test-key")
    monkeypatch.setenv("LLM_MODEL", "test-model")
    try:
        asyncio.run(post_and_wait(make_app(engine), payload("web-bff"), engine))
    finally:
        stop(llm)
    return llm


def saved_steps(engine: AsyncEngine) -> list[tuple[int, str]]:
    return [(row["turn"], row["role"]) for row in rows(engine, "messages")]


def test_one_tool_call_and_then_the_answer(
    engine: AsyncEngine, loki: FakeLoki, monkeypatch: pytest.MonkeyPatch
) -> None:
    run_job(engine, monkeypatch, [context_calls("web-frontend"), submit(GOOD_REPLY)])

    (job,) = rows(engine)
    assert job["status"] == "done"
    assert job["stop_reason"] == "answered"
    assert json.loads(job["reply"]) == GOOD_REPLY
    assert saved_steps(engine) == [
        (1, "system"),
        (1, "user"),
        (1, "assistant"),
        (1, "tool"),
        (2, "assistant"),
    ]
    tool_result = json.loads(rows(engine, "messages")[3]["content"])
    assert json.loads(tool_result["content"])["service"] == "web-frontend"


def test_llm_that_always_asks_for_more_stops_at_the_turn_limit(
    engine: AsyncEngine, loki: FakeLoki, monkeypatch: pytest.MonkeyPatch
) -> None:
    llm = run_job(engine, monkeypatch, [context_calls("web-frontend")] * (MAX_TURNS + 1))

    assert len(llm.requests) == MAX_TURNS
    (job,) = rows(engine)
    assert job["status"] == "failed"
    assert job["stop_reason"] == "turn_limit"
    assert json.loads(job["reply"]) == {"error": f"no final answer in {MAX_TURNS} turns"}
    expected = [(1, "system"), (1, "user")]
    for turn in range(1, MAX_TURNS + 1):
        if turn == MAX_TURNS:
            expected.append((turn, "user"))
        expected.append((turn, "assistant"))
        expected.append((turn, "tool"))
    assert saved_steps(engine) == expected


def test_unknown_service_goes_back_to_the_llm_and_then_it_answers(
    engine: AsyncEngine, loki: FakeLoki, monkeypatch: pytest.MonkeyPatch
) -> None:
    llm = run_job(engine, monkeypatch, [context_calls("no-such-service"), submit(GOOD_REPLY)])

    (job,) = rows(engine)
    assert job["status"] == "done"
    assert job["stop_reason"] == "answered"
    assert json.loads(job["reply"]) == GOOD_REPLY
    assert saved_steps(engine) == [
        (1, "system"),
        (1, "user"),
        (1, "assistant"),
        (1, "tool"),
        (2, "assistant"),
    ]
    tool_result = json.loads(rows(engine, "messages")[3]["content"])
    assert json.loads(tool_result["content"]) == {"error": "unknown service: no-such-service"}
    assert llm.requests[1]["body"]["messages"][-1] == tool_result


def test_two_failed_llm_calls_fail_the_job(
    engine: AsyncEngine, loki: FakeLoki, monkeypatch: pytest.MonkeyPatch
) -> None:
    no_answer = {"content": None}
    llm = run_job(engine, monkeypatch, [no_answer, no_answer, submit(GOOD_REPLY)])

    assert len(llm.requests) == MAX_FAILURES
    (job,) = rows(engine)
    assert job["status"] == "failed"
    assert job["stop_reason"] == "error"
    assert "LLM call failed" in json.loads(job["reply"])["error"]
    assert saved_steps(engine) == [(1, "system"), (1, "user"), (1, "error"), (2, "error")]
