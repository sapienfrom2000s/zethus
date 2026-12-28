import asyncio
import json
import sqlite3
import threading
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

import pytest

from test_llm import GOOD_REPLY, start, stop, submit
from test_queries import FakeLoki
from zethus.alertmanager.handler import handler as alertmanager_handler
from zethus.db import Jobs, Messages, open_db
from zethus.llm import MAX_TURNS
from zethus.webhook_handler import WebhookHandler, reply_text

FIXTURES = Path(__file__).parent / "fixtures" / "alertmanager"
NOW = datetime(2026, 12, 3, 10, 16, tzinfo=UTC)
WINDOW = timedelta(minutes=15)
DATA_DIR = Path(__file__).resolve().parent.parent / "data"


def load(name: str) -> bytes:
    with open(FIXTURES / f"{name}.json", "rb") as f:
        return f.read()


def handle(db_path: str, name: str, now: datetime = NOW) -> tuple[int, dict[str, int]]:
    payload = json.loads(load(name))
    return alertmanager_handler(payload, Jobs(open_db(db_path)), WINDOW, now)


@pytest.fixture
def db_path(tmp_path: Path) -> str:
    return str(tmp_path / "test.sqlite3")


def rows(db_path: str, table: str = "jobs") -> list[dict[str, Any]]:
    connection = sqlite3.connect(db_path)
    connection.row_factory = sqlite3.Row
    return [dict(r) for r in connection.execute(f"SELECT * FROM {table} ORDER BY id")]


def test_database_of_an_older_version_still_opens(db_path: str) -> None:
    connection = sqlite3.connect(db_path)
    connection.execute(
        "CREATE TABLE jobs (id INTEGER PRIMARY KEY, status TEXT NOT NULL, dedup_key TEXT NOT NULL,"
        " alert TEXT NOT NULL, raw_payload TEXT NOT NULL, received_at TEXT NOT NULL,"
        " prompt TEXT NOT NULL DEFAULT '', reply TEXT NOT NULL DEFAULT '')"
    )
    connection.execute("INSERT INTO jobs VALUES (1, 'done', 'k', '{}', '{}', 't', 'p', 'r')")
    connection.commit()

    messages = Messages(open_db(db_path), 1)
    messages.add_message(1, {"role": "user", "content": "hello"})

    (job,) = rows(db_path)
    assert (job["prompt"], job["stop_reason"]) == ("p", "")
    (message,) = rows(db_path, "messages")
    assert (message["job_id"], message["turn"], message["role"]) == (1, 1, "user")
    assert json.loads(message["content"]) == {"role": "user", "content": "hello"}


def test_first_alert_starts_a_job(db_path: str) -> None:
    status, body = handle(db_path, "firing_one")

    assert status == 202
    assert body == {"accepted": 1, "duplicates": 0}
    (row,) = rows(db_path)
    assert row["status"] == "pending"
    assert row["dedup_key"] == "checkout-api/HighErrorRate"
    assert json.loads(row["alert"])["service"] == "checkout-api"
    assert json.loads(row["raw_payload"])["fingerprint"] == "a1b2c3d4e5f6a7b8"
    assert row["received_at"] == NOW.isoformat()


def test_same_alert_again_within_window_starts_no_job(db_path: str) -> None:
    handle(db_path, "firing_one")

    status, body = handle(db_path, "firing_one", now=NOW + timedelta(minutes=10))

    assert status == 202
    assert body == {"accepted": 0, "duplicates": 1}
    assert len(rows(db_path)) == 1


def test_same_alert_after_window_starts_a_new_job(db_path: str) -> None:
    handle(db_path, "firing_one")

    _, body = handle(db_path, "firing_one", now=NOW + timedelta(minutes=16))

    assert body["accepted"] == 1
    assert len(rows(db_path)) == 2


def test_resolved_alert_starts_no_job(db_path: str) -> None:
    _, body = handle(db_path, "resolved")

    assert body == {"accepted": 0, "duplicates": 0}
    assert rows(db_path) == []


def test_one_alert_per_job(db_path: str) -> None:
    _, body = handle(db_path, "firing_two")

    assert body == {"accepted": 2, "duplicates": 0}
    assert [r["dedup_key"] for r in rows(db_path)] == [
        "checkout-api/HighErrorRate",
        "payment-worker/PodCrashLooping",
    ]


def make_app(db_path: str, webhook_token: str | None = None) -> WebhookHandler:
    connection = open_db(db_path)
    return WebhookHandler(
        Jobs(connection), connection, webhook_token=webhook_token, data_dir=DATA_DIR
    )


def post(
    app: WebhookHandler, body: bytes, token: str | None = None, path: str = "/webhook/alertmanager"
) -> tuple[int, dict[str, Any]]:
    return asyncio.run(post_async(app, body, token, path))


async def post_async(
    app: WebhookHandler, body: bytes, token: str | None = None, path: str = "/webhook/alertmanager"
) -> tuple[int, dict[str, Any]]:
    headers = [(b"content-type", b"application/json")]
    if token is not None:
        headers.append((b"authorization", f"Bearer {token}".encode()))
    scope = {"type": "http", "method": "POST", "path": path, "headers": headers}
    sent: list[dict[str, Any]] = []

    async def receive() -> dict[str, Any]:
        return {"type": "http.request", "body": body, "more_body": False}

    async def send(message: dict[str, Any]) -> None:
        sent.append(message)

    await app(scope, receive, send)
    return sent[0]["status"], json.loads(sent[1]["body"])


def payload(service: str) -> bytes:
    alert = {
        "status": "firing",
        "labels": {"alertname": "HighErrorRate", "service": service},
        "annotations": {"summary": "error rate is above 5%"},
        "startsAt": "2026-12-17T12:00:00Z",
    }
    return json.dumps({"alerts": [alert]}).encode()


def test_post_sample_payload_answers_202(db_path: str) -> None:
    app = make_app(db_path)

    status, body = post(app, load("firing_one"))

    assert status == 202
    assert body == {"accepted": 1, "duplicates": 0}
    assert len(rows(db_path)) == 1


def test_post_twice_is_deduplicated(db_path: str) -> None:
    app = make_app(db_path)

    post(app, load("firing_one"))
    _, body = post(app, load("firing_one"))

    assert body["duplicates"] == 1
    assert len(rows(db_path)) == 1


def test_wrong_path_is_404(db_path: str) -> None:
    app = make_app(db_path)

    status, _ = post(app, load("firing_one"), path="/webhook/pagerduty")

    assert status == 404
    assert rows(db_path) == []


def test_body_that_is_not_json_is_400(db_path: str) -> None:
    app = make_app(db_path)

    status, body = post(app, b"not json")

    assert status == 400
    assert body == {"error": "body is not valid JSON"}


def test_payload_we_cannot_read_is_400(db_path: str) -> None:
    app = make_app(db_path)

    status, body = post(app, b'{"alerts": "not a list"}')

    assert status == 400
    assert body == {"error": "payload has no 'alerts' list"}


def test_with_a_token_set_the_request_must_send_it(db_path: str) -> None:
    app = make_app(db_path, webhook_token="s3cret")

    assert post(app, load("firing_one"))[0] == 401
    assert post(app, load("firing_one"), token="wrong")[0] == 401
    assert rows(db_path) == []

    status, _ = post(app, load("firing_one"), token="s3cret")

    assert status == 202
    assert len(rows(db_path)) == 1


def test_webhook_starts_the_analysis_and_stores_the_reply(
    db_path: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    loki = FakeLoki()
    threading.Thread(target=loki.serve_forever, daemon=True).start()
    llm = start([submit(GOOD_REPLY)])
    monkeypatch.setenv("LOKI_URL", loki.url)
    monkeypatch.setenv("LLM_BASE_URL", llm.url)
    monkeypatch.setenv("LLM_API_KEY", "test-key")
    monkeypatch.setenv("LLM_MODEL", "test-model")
    app = make_app(db_path)

    async def post_and_wait() -> int:
        status, _ = await post_async(app, payload("web-bff"))
        for _ in range(200):
            await asyncio.sleep(0.01)
            if rows(db_path)[0]["status"] != "running":
                break
        return status

    try:
        status = asyncio.run(post_and_wait())
    finally:
        loki.shutdown()
        loki.server_close()
        stop(llm)

    assert status == 202
    (row,) = rows(db_path)
    assert row["status"] == "done"
    assert json.loads(row["reply"]) == GOOD_REPLY
    assert row["stop_reason"] == "answered"
    prompt, answer = rows(db_path, "messages")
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

    text = reply_text(alert, GOOD_REPLY)

    assert text.splitlines() == [
        "web-bff / HighErrorRate (critical)",
        "error rate is above 5%",
        "Hypothesis: Postgres is slow.",
        "Evidence:",
        '  > log=error msg="database query timeout" db=postgres',
        "Confidence: 80 / 100",
        "Next step: Check the last deploy of web-bff.",
    ]


def test_bad_llm_answer_marks_the_job_failed(
    db_path: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    loki = FakeLoki()
    threading.Thread(target=loki.serve_forever, daemon=True).start()
    llm = start(["not a tool call"] * MAX_TURNS)
    monkeypatch.setenv("LOKI_URL", loki.url)
    monkeypatch.setenv("LLM_BASE_URL", llm.url)
    monkeypatch.setenv("LLM_API_KEY", "test-key")
    monkeypatch.setenv("LLM_MODEL", "test-model")
    app = make_app(db_path)

    async def post_and_wait() -> None:
        await post_async(app, payload("web-bff"))
        for _ in range(200):
            await asyncio.sleep(0.01)
            if rows(db_path)[0]["status"] != "running":
                break

    try:
        asyncio.run(post_and_wait())
    finally:
        loki.shutdown()
        loki.server_close()
        stop(llm)

    (row,) = rows(db_path)
    assert row["status"] == "failed"
    assert "no final answer" in json.loads(row["reply"])["error"]
    assert row["stop_reason"] == "turn_limit"
    assert rows(db_path, "messages")[-1]["turn"] == MAX_TURNS


def test_unknown_service_marks_the_job_failed(db_path: str) -> None:
    app = make_app(db_path)

    async def post_and_wait() -> None:
        await post_async(app, payload("no-such-service"))
        for _ in range(200):
            await asyncio.sleep(0.01)
            if rows(db_path)[0]["status"] != "running":
                break

    asyncio.run(post_and_wait())

    (row,) = rows(db_path)
    assert row["status"] == "failed"
    assert "unknown service" in json.loads(row["reply"])["error"]
    assert row["stop_reason"] == "error"
