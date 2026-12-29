import asyncio
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

import httpx
import pytest
from fastapi import FastAPI

from zethus.alertmanager.alerts import Alert
from zethus.db import open_db
from zethus.jobs import DONE, FAILED, RUNNING, Jobs
from zethus.login import SESSION_COOKIE
from zethus.messages import Messages
from zethus.server import create_app
from zethus.users import Users

NOW = datetime(2026, 12, 3, 10, 16, tzinfo=UTC)


@pytest.fixture
def app(tmp_path: Path) -> FastAPI:
    return create_app(open_db(str(tmp_path / "test.sqlite3")))


def get(app: FastAPI, path: str) -> tuple[int, dict[str, Any]]:
    return asyncio.run(get_async(app, path))


async def get_async(app: FastAPI, path: str) -> tuple[int, dict[str, Any]]:
    users = Users(app.state.connection)
    users.add("asha@example.com", "not used")
    cookies = {SESSION_COOKIE: users.start_session("asha@example.com", datetime.now(UTC))}
    transport = httpx.ASGITransport(app)
    async with httpx.AsyncClient(
        transport=transport, base_url="http://test", cookies=cookies
    ) as client:
        response = await client.get(path)
    return response.status_code, response.json()


def add_job(jobs: Jobs, service: str, received_at: datetime) -> int:
    alert = Alert(service, "HighErrorRate", "critical", received_at, "errors", {})
    job_id = jobs.insert_pending(alert, received_at, timedelta(minutes=15))
    assert job_id is not None
    return job_id


def test_jobs_of_every_status_newest_first(app: FastAPI) -> None:
    ids = []
    for minute, service in enumerate(["a", "b", "c", "d"]):
        ids.append(add_job(app.state.jobs, service, NOW + timedelta(minutes=minute)))
    app.state.jobs.set_status(ids[0], FAILED)
    app.state.jobs.set_status(ids[1], DONE)
    app.state.jobs.set_status(ids[2], RUNNING)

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


def test_one_job_with_its_messages_in_order(app: FastAPI) -> None:
    job_id = add_job(app.state.jobs, "a", NOW)
    other_id = add_job(app.state.jobs, "b", NOW)
    messages = Messages(app.state.connection, job_id)
    other_messages = Messages(app.state.connection, other_id)
    call = {"id": "1", "function": {"name": "query_logs", "arguments": '{"service": "a"}'}}
    messages.add_message(1, {"role": "user", "content": "prompt"})
    other_messages.add_message(1, {"role": "user", "content": "other job"})
    messages.add_message(1, {"role": "assistant", "content": None, "tool_calls": [call]})
    messages.add_message(1, {"role": "tool", "tool_call_id": "1", "content": "log lines"})
    app.state.jobs.save_job_result(job_id, '{"hypothesis": "disk is full"}', "answered")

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


def test_running_job_has_no_reply(app: FastAPI) -> None:
    job_id = add_job(app.state.jobs, "a", NOW)
    app.state.jobs.set_status(job_id, RUNNING)

    status, job = get(app, f"/api/jobs/{job_id}")

    assert status == 200
    assert (job["status"], job["reply"], job["messages"]) == ("running", None, [])


def test_failed_job_has_the_error(app: FastAPI) -> None:
    job_id = add_job(app.state.jobs, "a", NOW)
    app.state.jobs.mark_job_failed(job_id, "no final answer in 5 turns", "turn_limit")

    _, job = get(app, f"/api/jobs/{job_id}")

    assert job["reply"] == {"error": "no final answer in 5 turns"}
    assert job["stop_reason"] == "turn_limit"


@pytest.mark.parametrize("job_id", ["99", "abc", "-1", "", "9" * 30])
def test_job_that_does_not_exist_is_404(app: FastAPI, job_id: str) -> None:
    assert get(app, f"/api/jobs/{job_id}")[0] == 404
