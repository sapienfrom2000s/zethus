import asyncio
import json
import threading
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

import httpx
import pytest
from fastapi import FastAPI
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncEngine

from test_llm import GOOD_REPLY, start, stop, submit
from test_queries import FakeLoki
from zethus.alertmanager.handler import handler as alertmanager_handler
from zethus.jobs import Jobs
from zethus.llm import MAX_TURNS
from zethus.run_jobs import reply_text
from zethus.server import create_app

FIXTURES = Path(__file__).parent / "fixtures" / "alertmanager"
NOW = datetime(2026, 12, 3, 10, 16, tzinfo=UTC)
WINDOW = timedelta(minutes=15)
DATA_DIR = Path(__file__).resolve().parent.parent / "data"


def load(name: str) -> bytes:
    with open(FIXTURES / f"{name}.json", "rb") as f:
        return f.read()


def handle(engine: AsyncEngine, name: str, now: datetime = NOW) -> tuple[int, dict[str, int]]:
    payload = json.loads(load(name))
    return asyncio.run(alertmanager_handler(payload, Jobs(engine), WINDOW, now))


def rows(engine: AsyncEngine, table: str = "jobs") -> list[dict[str, Any]]:
    return asyncio.run(rows_async(engine, table))


async def rows_async(engine: AsyncEngine, table: str = "jobs") -> list[dict[str, Any]]:
    async with engine.begin() as conn:
        result = await conn.execute(text(f"SELECT * FROM {table} ORDER BY id"))
        return [dict(row) for row in result.mappings()]


def test_first_alert_starts_a_job(engine: AsyncEngine) -> None:
    status, body = handle(engine, "firing_one")

    assert status == 202
    assert body == {"accepted": 1, "duplicates": 0}
    (row,) = rows(engine)
    assert row["status"] == "pending"
    assert row["dedup_key"] == "checkout-api/HighErrorRate"
    assert json.loads(row["alert"])["service"] == "checkout-api"
    assert json.loads(row["raw_payload"])["fingerprint"] == "a1b2c3d4e5f6a7b8"
    assert row["received_at"] == NOW.isoformat()


def test_same_alert_again_within_window_starts_no_job(engine: AsyncEngine) -> None:
    handle(engine, "firing_one")

    status, body = handle(engine, "firing_one", now=NOW + timedelta(minutes=10))

    assert status == 202
    assert body == {"accepted": 0, "duplicates": 1}
    assert len(rows(engine)) == 1


async def add_from_many_connections(engine: AsyncEngine) -> list[tuple[int, dict[str, int]]]:
    alerts = json.loads(load("firing_one"))
    calls = [alertmanager_handler(alerts, Jobs(engine), WINDOW, NOW) for _ in range(10)]
    return await asyncio.gather(*calls)


def test_same_alert_many_times_at_once_starts_one_job(engine: AsyncEngine) -> None:
    results = asyncio.run(add_from_many_connections(engine))

    assert sum(body["accepted"] for _, body in results) == 1
    assert len(rows(engine)) == 1


async def take_from_many_connections(engine: AsyncEngine) -> list[list[int]]:
    return await asyncio.gather(*[Jobs(engine).take_pending() for _ in range(10)])


def test_each_pending_job_is_taken_only_once(engine: AsyncEngine) -> None:
    handle(engine, "firing_two")

    taken = []
    for job_ids in asyncio.run(take_from_many_connections(engine)):
        taken.extend(job_ids)

    assert sorted(taken) == [row["id"] for row in rows(engine)]
    assert [row["status"] for row in rows(engine)] == ["running", "running"]


def test_same_alert_after_window_starts_a_new_job(engine: AsyncEngine) -> None:
    handle(engine, "firing_one")

    _, body = handle(engine, "firing_one", now=NOW + timedelta(minutes=16))

    assert body["accepted"] == 1
    assert len(rows(engine)) == 2


def test_resolved_alert_starts_no_job(engine: AsyncEngine) -> None:
    _, body = handle(engine, "resolved")

    assert body == {"accepted": 0, "duplicates": 0}
    assert rows(engine) == []


def test_one_alert_per_job(engine: AsyncEngine) -> None:
    _, body = handle(engine, "firing_two")

    assert body == {"accepted": 2, "duplicates": 0}
    assert [r["dedup_key"] for r in rows(engine)] == [
        "checkout-api/HighErrorRate",
        "payment-worker/PodCrashLooping",
    ]


def make_app(engine: AsyncEngine, webhook_token: str | None = None) -> FastAPI:
    return create_app(engine, webhook_token, data_dir=DATA_DIR)


def post(
    app: FastAPI, body: bytes, token: str | None = None, path: str = "/webhook/alertmanager"
) -> tuple[int, dict[str, Any]]:
    return asyncio.run(post_async(app, body, token, path))


async def post_async(
    app: FastAPI, body: bytes, token: str | None = None, path: str = "/webhook/alertmanager"
) -> tuple[int, dict[str, Any]]:
    headers = {"content-type": "application/json"}
    if token is not None:
        headers["authorization"] = f"Bearer {token}"
    transport = httpx.ASGITransport(app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        response = await client.post(path, content=body, headers=headers)
    return response.status_code, response.json()


async def post_and_wait(app: FastAPI, body: bytes, engine: AsyncEngine) -> int:
    """Post one alert and wait until its job has ended."""
    status, _ = await post_async(app, body)
    for _ in range(200):
        await asyncio.sleep(0.01)
        if (await rows_async(engine))[0]["status"] != "running":
            break
    return status


def payload(service: str) -> bytes:
    alert = {
        "status": "firing",
        "labels": {"alertname": "HighErrorRate", "service": service},
        "annotations": {"summary": "error rate is above 5%"},
        "startsAt": "2026-12-17T12:00:00Z",
    }
    return json.dumps({"alerts": [alert]}).encode()


def test_post_sample_payload_answers_202(engine: AsyncEngine) -> None:
    app = make_app(engine)

    status, body = post(app, load("firing_one"))

    assert status == 202
    assert body == {"accepted": 1, "duplicates": 0}
    assert len(rows(engine)) == 1


def test_post_twice_is_deduplicated(engine: AsyncEngine) -> None:
    app = make_app(engine)

    post(app, load("firing_one"))
    _, body = post(app, load("firing_one"))

    assert body["duplicates"] == 1
    assert len(rows(engine)) == 1


def test_wrong_path_is_404(engine: AsyncEngine) -> None:
    app = make_app(engine)

    status, _ = post(app, load("firing_one"), path="/webhook/pagerduty")

    assert status == 404
    assert rows(engine) == []


def test_body_that_is_not_json_is_400(engine: AsyncEngine) -> None:
    app = make_app(engine)

    status, body = post(app, b"not json")

    assert status == 400
    assert body == {"error": "body is not valid JSON"}


def test_payload_we_cannot_read_is_400(engine: AsyncEngine) -> None:
    app = make_app(engine)

    status, body = post(app, b'{"alerts": "not a list"}')

    assert status == 400
    assert body == {"error": "payload has no 'alerts' list"}


def test_with_a_token_set_the_request_must_send_it(engine: AsyncEngine) -> None:
    app = make_app(engine, webhook_token="s3cret")

    assert post(app, load("firing_one"))[0] == 401
    assert post(app, load("firing_one"), token="wrong")[0] == 401
    assert rows(engine) == []

    status, _ = post(app, load("firing_one"), token="s3cret")

    assert status == 202
    assert len(rows(engine)) == 1


def test_webhook_starts_the_analysis_and_stores_the_reply(
    engine: AsyncEngine, monkeypatch: pytest.MonkeyPatch
) -> None:
    loki = FakeLoki()
    threading.Thread(target=loki.serve_forever, daemon=True).start()
    llm = start([submit(GOOD_REPLY)])
    monkeypatch.setenv("LOKI_URL", loki.url)
    monkeypatch.setenv("LLM_BASE_URL", llm.url)
    monkeypatch.setenv("LLM_API_KEY", "test-key")
    monkeypatch.setenv("LLM_MODEL", "test-model")
    app = make_app(engine)

    try:
        status = asyncio.run(post_and_wait(app, payload("web-bff"), engine))
    finally:
        loki.shutdown()
        loki.server_close()
        stop(llm)

    assert status == 202
    (row,) = rows(engine)
    assert row["status"] == "done"
    assert json.loads(row["reply"]) == GOOD_REPLY
    assert row["stop_reason"] == "answered"
    prompt, answer = rows(engine, "messages")
    assert (prompt["job_id"], prompt["role"], answer["role"]) == (row["id"], "user", "assistant")
    assert "web-bff" in prompt["content"]
    assert "test-key" not in prompt["content"] + answer["content"]


def test_reply_text_quotes_the_evidence() -> None:
    alert = {
        "service": "web-bff",
        "alert_name": "HighErrorRate",
        "severity": "critical",
        "description": "error rate is above 5%",
    }

    reply = reply_text(alert, GOOD_REPLY)

    assert reply.splitlines() == [
        "web-bff / HighErrorRate (critical)",
        "error rate is above 5%",
        "Hypothesis: Postgres is slow.",
        "Evidence:",
        '  > log=error msg="database query timeout" db=postgres',
        "Confidence: 80 / 100",
        "Next step: Check the last deploy of web-bff.",
    ]


def test_bad_llm_answer_marks_the_job_failed(
    engine: AsyncEngine, monkeypatch: pytest.MonkeyPatch
) -> None:
    loki = FakeLoki()
    threading.Thread(target=loki.serve_forever, daemon=True).start()
    llm = start(["not a tool call"] * MAX_TURNS)
    monkeypatch.setenv("LOKI_URL", loki.url)
    monkeypatch.setenv("LLM_BASE_URL", llm.url)
    monkeypatch.setenv("LLM_API_KEY", "test-key")
    monkeypatch.setenv("LLM_MODEL", "test-model")
    app = make_app(engine)

    try:
        asyncio.run(post_and_wait(app, payload("web-bff"), engine))
    finally:
        loki.shutdown()
        loki.server_close()
        stop(llm)

    (row,) = rows(engine)
    assert row["status"] == "failed"
    assert "no final answer" in json.loads(row["reply"])["error"]
    assert row["stop_reason"] == "turn_limit"
    assert rows(engine, "messages")[-1]["turn"] == MAX_TURNS


def test_unknown_service_marks_the_job_failed(engine: AsyncEngine) -> None:
    app = make_app(engine)

    asyncio.run(post_and_wait(app, payload("no-such-service"), engine))

    (row,) = rows(engine)
    assert row["status"] == "failed"
    assert "unknown service" in json.loads(row["reply"])["error"]
    assert row["stop_reason"] == "error"
