import asyncio
import json
import logging
import re
import secrets
import sqlite3
from collections.abc import Awaitable, Callable
from dataclasses import dataclass, field
from datetime import timedelta
from pathlib import Path
from typing import Any

from zethus.alertmanager.alerts import InvalidPayload
from zethus.alertmanager.handler import handler as alertmanager_handler
from zethus.analysis import analyze
from zethus.db import RUNNING, Jobs, Messages

log = logging.getLogger(__name__)

WEBHOOK_PATH = "/webhook/alertmanager"
JOBS_PATH = "/api/jobs"
JOB_PATH = re.compile(r"/api/jobs/([0-9]{1,18})")
DEFAULT_DEDUP_MINUTES = 15

def reply_text(alert: dict[str, str], reply: dict[str, object]) -> str:
    lines = [
        f"{alert.get('service')} / {alert.get('alert_name')} ({alert.get('severity')})",
        str(alert.get("description", "")),
        f"Hypothesis: {reply['hypothesis']}",
        "Evidence:",
    ]
    evidence = reply["evidence"]
    if isinstance(evidence, list):
        for item in evidence:
            lines.append(f"  > {item}")
    lines.append(f"Confidence: {reply['confidence']} / 100")
    lines.append(f"Next step: {reply['next_step']}")
    return "\n".join(lines)


# ASGI, the interface uvicorn calls: `scope` describes the request, `receive`
# gives the request body in pieces, `send` takes the response.
Scope = dict[str, Any]
Message = dict[str, Any]
Receive = Callable[[], Awaitable[Message]]
Send = Callable[[Message], Awaitable[None]]


@dataclass
class WebhookHandler:
    jobs: Jobs
    connection: sqlite3.Connection
    webhook_token: str | None = field(default=None, repr=False)
    dedup_window: timedelta = timedelta(minutes=DEFAULT_DEDUP_MINUTES)
    data_dir: Path = Path("data")

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            return
        if scope["method"] == "GET":
            await self._answer_get(scope["path"], send)
            return
        if (scope["method"], scope["path"]) != ("POST", WEBHOOK_PATH):
            await _send_json(send, 404, {"error": "not found"})
            return
        if not self._authorized(scope):
            await _send_json(send, 401, {"error": "unauthorized"})
            return

        body = await _read_body(receive)
        try:
            payload = json.loads(body)
        except ValueError:
            await _send_json(send, 400, {"error": "body is not valid JSON"})
            return

        try:
            status, response = alertmanager_handler(payload, self.jobs, self.dedup_window)
        except InvalidPayload as e:
            await _send_json(send, 400, {"error": str(e)})
            return
        await _send_json(send, status, response)
        self._start_pending_jobs()

    async def _answer_get(self, path: str, send: Send) -> None:
        if path == JOBS_PATH:
            await _send_json(send, 200, {"jobs": self.jobs.list_jobs()})
            return
        match = JOB_PATH.fullmatch(path)
        job = self.jobs.get_job(int(match[1])) if match else None
        if job is None:
            await _send_json(send, 404, {"error": "not found"})
            return
        job["messages"] = Messages(self.connection, job["id"]).list_messages()
        await _send_json(send, 200, job)

    def _start_pending_jobs(self) -> None:
        for job_id in self.jobs.pending_ids():
            self.jobs.set_status(job_id, RUNNING)
            asyncio.create_task(self._run_job(job_id))

    async def _run_job(self, job_id: int) -> None:
        alert = self.jobs.get_alert(job_id)
        log.info("job %d started: %s", job_id, alert.get("service"))
        try:
            messages = Messages(self.connection, job_id)
            result = await analyze(alert, self.data_dir, messages)
        except Exception as error:
            log.exception("job %d failed", job_id)
            self.jobs.mark_job_failed(job_id, f"{type(error).__name__}: {error}", "error")
            return
        if result["reply"] is None:
            log.error("job %d failed: %s", job_id, result["error"])
            self.jobs.mark_job_failed(job_id, result["error"], result["stop_reason"])
            return
        self.jobs.save_job_result(job_id, json.dumps(result["reply"]), result["stop_reason"])
        log.info("job %d done\n%s", job_id, reply_text(alert, result["reply"]))

    def _authorized(self, scope: Scope) -> bool:
        if self.webhook_token is None:
            return True
        expected = f"Bearer {self.webhook_token}".encode()
        for name, value in scope.get("headers", []):
            if name == b"authorization":
                return secrets.compare_digest(value, expected)
        return False


async def _read_body(receive: Receive) -> bytes:
    chunks = []
    while True:
        message = await receive()
        chunks.append(message.get("body", b""))
        if not message.get("more_body", False):
            return b"".join(chunks)


async def _send_json(send: Send, status: int, body: dict[str, Any]) -> None:
    data = json.dumps(body).encode()
    await send(
        {
            "type": "http.response.start",
            "status": status,
            "headers": [
                (b"content-type", b"application/json"),
                (b"content-length", str(len(data)).encode()),
            ],
        }
    )
    await send({"type": "http.response.body", "body": data})
