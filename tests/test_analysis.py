import asyncio
import threading
from datetime import UTC, datetime

import pytest
from scripts.save_setup_notes import save_setup_notes
from sqlalchemy.ext.asyncio import AsyncEngine

from test_llm import ALERT, GOOD_REPLY, FakeMessages, start, stop, submit
from test_queries import FakeLoki
from zethus.analysis import analyze
from zethus.system_prompt import INSTRUCTIONS

NOW = datetime(2026, 12, 17, 12, 0, tzinfo=UTC)


@pytest.fixture
def loki_env(monkeypatch: pytest.MonkeyPatch) -> FakeLoki:
    server = FakeLoki()
    threading.Thread(target=server.serve_forever, daemon=True).start()
    monkeypatch.setenv("LOKI_URL", server.url)
    yield server
    server.shutdown()
    server.server_close()


@pytest.fixture
def llm_env(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("LLM_API_KEY", "test-key")
    monkeypatch.setenv("LLM_MODEL", "test-model")


def test_analyze_sends_context_and_logs_to_the_llm(
    engine: AsyncEngine,
    loki_env: FakeLoki,
    llm_env: None,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    asyncio.run(save_setup_notes("Everything runs on Kubernetes.", engine))
    server = start([submit(GOOD_REPLY)])
    monkeypatch.setenv("LLM_BASE_URL", server.url)
    try:
        messages = FakeMessages()
        result = asyncio.run(analyze(ALERT, engine, messages, NOW))
    finally:
        stop(server)

    assert result["reply"] == GOOD_REPLY
    system, user = server.requests[0]["body"]["messages"]
    assert system["content"].startswith(INSTRUCTIONS)
    assert system["content"].endswith("Everything runs on Kubernetes.")
    prompt = user["content"]
    assert "All the data is in postgres" in prompt
    assert "line 0 for" in prompt


def test_unknown_service_raises(engine: AsyncEngine) -> None:
    messages = FakeMessages()
    with pytest.raises(ValueError, match="unknown service"):
        asyncio.run(analyze({"service": "no-such-service"}, engine, messages, NOW))
