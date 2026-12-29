import asyncio
import json
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

import pytest

from zethus.alertmanager.alerts import Alert
from zethus.db import DONE, FAILED, RUNNING, Jobs, Messages, open_db
from zethus.webhook_handler import WebhookHandler

NOW = datetime(2026, 12, 3, 10, 16, tzinfo=UTC)


@pytest.fixture
def app(tmp_path: Path) -> WebhookHandler:
    connection = open_db(str(tmp_path / "test.sqlite3"))
    return WebhookHandler(Jobs(connection), connection)


def get(app: WebhookHandler, path: str) -> tuple[int, dict[str, Any]]:
    sent: list[dict[str, Any]] = []

    async def receive() -> dict[str, Any]:
        return {"type": "http.request", "body": b"", "more_body": False}

    async def send(message: dict[str, Any]) -> None:
        sent.append(message)

    scope = {"type": "http", "method": "GET", "path": path, "headers": []}
    asyncio.run(app(scope, receive, send))
    return sent[0]["status"], json.loads(sent[1]["body"])


def add_job(jobs: Jobs, service: str, received_at: datetime) -> int:
    alert = Alert(service, "HighErrorRate", "critical", received_at, "errors", {})
    job_id = jobs.insert_pending(alert, received_at, timedelta(minutes=15))
    assert job_id is not None
    return job_id


def test_jobs_of_every_status_newest_first(app: WebhookHandler) -> None:
    ids = []
    for minute, service in enumerate(["a", "b", "c", "d"]):
        ids.append(add_job(app.jobs, service, NOW + timedelta(minutes=minute)))
    app.jobs.set_status(ids[0], FAILED)
    app.jobs.set_status(ids[1], DONE)
    app.jobs.set_status(ids[2], RUNNING)

    status, body = get(app, "/api/jobs")

    assert status == 200
    jobs = body["jobs"]
    assert [job["status"] for job in jobs] == ["pending", "running", "done", "failed"]
    assert jobs[3] == {
        "id": ids[0],
        "received_at": NOW.isoformat(),
        "service": "a",
        "alert_name": "HighErrorRate",
        "severity": "critical",
        "status": "failed",
    }


def test_one_job_with_its_messages_in_order(app: WebhookHandler) -> None:
    job_id = add_job(app.jobs, "a", NOW)
    other_id = add_job(app.jobs, "b", NOW)
    messages = Messages(app.connection, job_id)
    call = {"id": "1", "function": {"name": "query_logs", "arguments": '{"service": "a"}'}}
    messages.add_message(1, {"role": "user", "content": "prompt"})
    Messages(app.connection, other_id).add_message(1, {"role": "user", "content": "other job"})
    messages.add_message(1, {"role": "assistant", "content": None, "tool_calls": [call]})
    messages.add_message(1, {"role": "tool", "tool_call_id": "1", "content": "log lines"})
    app.jobs.save_job_result(job_id, '{"hypothesis": "disk is full"}', "answered")

    status, job = get(app, f"/api/jobs/{job_id}")

    assert status == 200
    assert (job["id"], job["status"], job["stop_reason"]) == (job_id, "done", "answered")
    assert job["alert"]["service"] == "a"
    assert job["reply"] == {"hypothesis": "disk is full"}
    assert [(m["role"], m["text"]) for m in job["messages"]] == [
        ("user", "prompt"),
        ("assistant", ""),
        ("tool", "log lines"),
    ]
    assert job["messages"][1]["tool_calls"] == [
        {"name": "query_logs", "arguments": '{"service": "a"}'}
    ]


def test_running_job_has_no_reply(app: WebhookHandler) -> None:
    job_id = add_job(app.jobs, "a", NOW)
    app.jobs.set_status(job_id, RUNNING)

    status, job = get(app, f"/api/jobs/{job_id}")

    assert status == 200
    assert (job["status"], job["reply"], job["messages"]) == ("running", None, [])


def test_failed_job_has_the_error(app: WebhookHandler) -> None:
    job_id = add_job(app.jobs, "a", NOW)
    app.jobs.mark_job_failed(job_id, "no final answer in 5 turns", "turn_limit")

    _, job = get(app, f"/api/jobs/{job_id}")

    assert job["reply"] == {"error": "no final answer in 5 turns"}
    assert job["stop_reason"] == "turn_limit"


@pytest.mark.parametrize("job_id", ["99", "abc", "-1", "", "9" * 30])
def test_job_that_does_not_exist_is_404(app: WebhookHandler, job_id: str) -> None:
    assert get(app, f"/api/jobs/{job_id}")[0] == 404
