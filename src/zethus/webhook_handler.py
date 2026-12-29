import json
import re
import secrets
import sqlite3
from collections.abc import Awaitable, Callable, MutableMapping
from dataclasses import dataclass, field
from datetime import timedelta
from pathlib import Path
from typing import Any

from zethus.alertmanager.alerts import InvalidPayload
from zethus.alertmanager.handler import handler as alertmanager_handler
from zethus.db import Jobs, Messages
from zethus.run_jobs import start_pending_jobs

WEBHOOK_PATH = "/webhook/alertmanager"
JOBS_PATH = "/api/jobs"
JOB_PATH = re.compile(r"/api/jobs/([0-9]{1,18})")
DEFAULT_DEDUP_MINUTES = 15

# ASGI, the interface uvicorn calls: `scope` describes the request, `receive`
# gives the request body in pieces, `send` takes the response.
Scope = MutableMapping[str, Any]
Message = MutableMapping[str, Any]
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
        start_pending_jobs(self.jobs, self.connection, self.data_dir)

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
