import asyncio
import json
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

import pytest

from zethus.alertmanager.alerts import Alert
from zethus.db import DONE, FAILED, RUNNING, Jobs, open_db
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
