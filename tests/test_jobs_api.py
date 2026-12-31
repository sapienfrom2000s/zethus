import asyncio
from datetime import UTC, datetime, timedelta
from typing import Any

import httpx
import pytest
from fastapi import FastAPI
from sqlalchemy.ext.asyncio import AsyncEngine

from zethus.alertmanager.alerts import Alert
from zethus.jobs import Jobs
from zethus.messages import Messages
from zethus.routes.login import SESSION_COOKIE
from zethus.server import create_app
from zethus.users import Users

NOW = datetime(2026, 12, 3, 10, 16, tzinfo=UTC)


@pytest.fixture
def app(engine: AsyncEngine) -> FastAPI:
    return create_app(engine)


def get(app: FastAPI, path: str) -> tuple[int, dict[str, Any]]:
    return asyncio.run(get_async(app, path))


async def get_async(app: FastAPI, path: str) -> tuple[int, dict[str, Any]]:
    users = Users(app.state.engine)
    await users.add("asha@example.com", "not used")
    cookies = {SESSION_COOKIE: await users.start_session("asha@example.com", datetime.now(UTC))}
    transport = httpx.ASGITransport(app)
    async with httpx.AsyncClient(
        transport=transport, base_url="http://test", cookies=cookies
    ) as client:
        response = await client.get(path)
    return response.status_code, response.json()


def add_job(jobs: Jobs, service: str, received_at: datetime) -> int:
    alert = Alert(service, "HighErrorRate", "critical", received_at, "errors", {})
    job_id = asyncio.run(jobs.insert_pending(alert, received_at, timedelta(minutes=15)))
    assert job_id is not None
    return job_id


def test_jobs_of_every_status_newest_first(app: FastAPI) -> None:
    jobs = app.state.jobs
    ids = []
    for minute, service in enumerate(["a", "b", "c"]):
        ids.append(add_job(jobs, service, NOW + timedelta(minutes=minute)))
    asyncio.run(jobs.take_pending())
    asyncio.run(jobs.mark_job_failed(ids[0], "no answer", "error"))
    asyncio.run(jobs.save_job_result(ids[1], "{}", "answered"))
    add_job(jobs, "d", NOW + timedelta(minutes=3))

    status, body = get(app, "/api/jobs")

    assert status == 200
    listed = body["jobs"]
    assert [job["status"] for job in listed] == ["pending", "running", "done", "failed"]
    assert listed[3] == {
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
    messages = Messages(app.state.engine, job_id)
    other_messages = Messages(app.state.engine, other_id)
    call = {"id": "1", "function": {"name": "query_logs", "arguments": '{"service": "a"}'}}
    answer = {"role": "assistant", "content": None, "tool_calls": [call]}
    tool_result = {"role": "tool", "tool_call_id": "1", "content": "log lines"}
    asyncio.run(messages.add_message(1, {"role": "user", "content": "prompt"}))
    asyncio.run(other_messages.add_message(1, {"role": "user", "content": "other job"}))
    asyncio.run(messages.add_message(1, answer))
    asyncio.run(messages.add_message(1, tool_result))
    reply = '{"hypothesis": "disk is full"}'
    asyncio.run(app.state.jobs.save_job_result(job_id, reply, "answered"))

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
    asyncio.run(app.state.jobs.take_pending())

    status, job = get(app, f"/api/jobs/{job_id}")

    assert status == 200
    assert (job["status"], job["reply"], job["messages"]) == ("running", None, [])


def test_failed_job_has_the_error(app: FastAPI) -> None:
    job_id = add_job(app.state.jobs, "a", NOW)
    asyncio.run(app.state.jobs.mark_job_failed(job_id, "no final answer in 5 turns", "turn_limit"))

    _, job = get(app, f"/api/jobs/{job_id}")

    assert job["reply"] == {"error": "no final answer in 5 turns"}
    assert job["stop_reason"] == "turn_limit"


@pytest.mark.parametrize("job_id", ["99", "abc", "-1", "", "9" * 30])
def test_job_that_does_not_exist_is_404(app: FastAPI, job_id: str) -> None:
    assert get(app, f"/api/jobs/{job_id}")[0] == 404
