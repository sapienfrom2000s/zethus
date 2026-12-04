"""The receiver: POST a payload → 202, dedup, one pending row per alert."""

import asyncio
import json
import sqlite3
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

import pytest

from zethus.receiver import Receiver
from zethus.runlog import open_run_log

FIXTURES = Path(__file__).parent / "fixtures" / "alertmanager"
NOW = datetime(2026, 12, 3, 10, 16, tzinfo=UTC)


def load(name: str) -> bytes:
    with open(FIXTURES / f"{name}.json", "rb") as f:
        return f.read()


@pytest.fixture
def db_path(tmp_path: Path) -> str:
    return str(tmp_path / "runlog.sqlite3")


def rows(db_path: str) -> list[dict[str, Any]]:
    connection = sqlite3.connect(db_path)
    connection.row_factory = sqlite3.Row
    return [dict(r) for r in connection.execute("SELECT * FROM run ORDER BY id")]


def test_first_alert_starts_a_run(db_path: str) -> None:
    receiver = Receiver(open_run_log(db_path))

    status, body = receiver.handle_alertmanager(json.loads(load("firing_one")), now=NOW)

    assert status == 202
    assert body == {"accepted": 1, "duplicates": 0, "skipped": 0}
    (row,) = rows(db_path)
    assert row["status"] == "pending"
    assert row["dedup_key"] == "checkout-api/HighErrorRate"
    assert json.loads(row["alert"])["service"] == "checkout-api"
    assert json.loads(row["raw_payload"])["fingerprint"] == "a1b2c3d4e5f6a7b8"
    assert row["received_at"] == NOW.isoformat()


def test_same_alert_again_within_window_starts_no_run(db_path: str) -> None:
    receiver = Receiver(open_run_log(db_path), dedup_window=timedelta(minutes=15))
    payload = json.loads(load("firing_one"))
    receiver.handle_alertmanager(payload, now=NOW)

    status, body = receiver.handle_alertmanager(payload, now=NOW + timedelta(minutes=10))

    assert status == 202
    assert body == {"accepted": 0, "duplicates": 1, "skipped": 0}
    assert len(rows(db_path)) == 1


def test_same_alert_after_window_starts_a_new_run(db_path: str) -> None:
    receiver = Receiver(open_run_log(db_path), dedup_window=timedelta(minutes=15))
    payload = json.loads(load("firing_one"))
    receiver.handle_alertmanager(payload, now=NOW)

    _, body = receiver.handle_alertmanager(payload, now=NOW + timedelta(minutes=16))

    assert body["accepted"] == 1
    assert len(rows(db_path)) == 2


def test_resolved_alert_starts_no_run(db_path: str) -> None:
    receiver = Receiver(open_run_log(db_path))

    _, body = receiver.handle_alertmanager(json.loads(load("resolved")), now=NOW)

    assert body == {"accepted": 0, "duplicates": 0, "skipped": 1}
    assert rows(db_path) == []


def test_one_alert_per_run(db_path: str) -> None:
    receiver = Receiver(open_run_log(db_path))

    _, body = receiver.handle_alertmanager(json.loads(load("firing_two")), now=NOW)

    assert body == {"accepted": 2, "duplicates": 0, "skipped": 0}
    assert [r["dedup_key"] for r in rows(db_path)] == [
        "checkout-api/HighErrorRate",
        "payment-worker/PodCrashLooping",
    ]


# --- HTTP layer (the ASGI app the server calls) ---


def post(
    app: Receiver, body: bytes, token: str | None = None, path: str = "/webhook/alertmanager"
) -> tuple[int, dict[str, Any]]:
    """Call the app the way the uvicorn server would, and return status + JSON."""
    headers = [(b"content-type", b"application/json")]
    if token is not None:
        headers.append((b"authorization", f"Bearer {token}".encode()))
    scope = {"type": "http", "method": "POST", "path": path, "headers": headers}
    sent: list[dict[str, Any]] = []

    async def receive() -> dict[str, Any]:
        return {"type": "http.request", "body": body, "more_body": False}

    async def send(message: dict[str, Any]) -> None:
        sent.append(message)

    asyncio.run(app(scope, receive, send))
    return sent[0]["status"], json.loads(sent[1]["body"])


def test_post_sample_payload_answers_202(db_path: str) -> None:
    app = Receiver(open_run_log(db_path))

    status, body = post(app, load("firing_one"))

    assert status == 202
    assert body == {"accepted": 1, "duplicates": 0, "skipped": 0}
    assert len(rows(db_path)) == 1


def test_post_twice_is_deduplicated(db_path: str) -> None:
    app = Receiver(open_run_log(db_path))

    post(app, load("firing_one"))
    _, body = post(app, load("firing_one"))

    assert body["duplicates"] == 1
    assert len(rows(db_path)) == 1


def test_wrong_path_is_404(db_path: str) -> None:
    app = Receiver(open_run_log(db_path))

    status, _ = post(app, load("firing_one"), path="/webhook/pagerduty")

    assert status == 404
    assert rows(db_path) == []


def test_body_that_is_not_json_is_400(db_path: str) -> None:
    app = Receiver(open_run_log(db_path))

    status, body = post(app, b"not json")

    assert status == 400
    assert body == {"error": "body is not valid JSON"}


def test_payload_we_cannot_read_is_400(db_path: str) -> None:
    app = Receiver(open_run_log(db_path))

    status, body = post(app, b'{"alerts": "not a list"}')

    assert status == 400
    assert body == {"error": "payload has no 'alerts' list"}


def test_body_over_one_mb_is_413(db_path: str) -> None:
    app = Receiver(open_run_log(db_path))

    status, body = post(app, b"x" * 1_000_001)

    assert status == 413
    assert body == {"error": "body too large"}


def test_with_a_token_set_the_request_must_send_it(db_path: str) -> None:
    app = Receiver(open_run_log(db_path), webhook_token="s3cret")

    assert post(app, load("firing_one"))[0] == 401
    assert post(app, load("firing_one"), token="wrong")[0] == 401
    assert rows(db_path) == []

    status, _ = post(app, load("firing_one"), token="s3cret")

    assert status == 202
    assert len(rows(db_path)) == 1
