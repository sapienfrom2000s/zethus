import asyncio
import threading
from datetime import UTC, datetime
from pathlib import Path

import pytest

from test_llm import ALERT, GOOD_REPLY, start, stop, submit
from test_queries import FakeLoki
from zethus.analysis import analyze
from zethus.db import open_db
from zethus.messages import Messages

DATA_DIR = Path(__file__).resolve().parent.parent / "data"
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
    loki_env: FakeLoki, llm_env: None, monkeypatch: pytest.MonkeyPatch
) -> None:
    server = start([submit(GOOD_REPLY)])
    monkeypatch.setenv("LLM_BASE_URL", server.url)
    try:
        messages = Messages(open_db(":memory:"), 1)
        result = asyncio.run(analyze(ALERT, DATA_DIR, messages, NOW))
    finally:
        stop(server)

    assert result["reply"] == GOOD_REPLY
    prompt = server.requests[0]["body"]["messages"][0]["content"]
    assert "All the data is in postgres" in prompt
    assert "line 0 for" in prompt


def test_unknown_service_raises(monkeypatch: pytest.MonkeyPatch) -> None:
    messages = Messages(open_db(":memory:"), 1)
    with pytest.raises(ValueError, match="unknown service"):
        asyncio.run(analyze({"service": "no-such-service"}, DATA_DIR, messages, NOW))
