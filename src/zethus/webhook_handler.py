import json
import sqlite3
from collections.abc import Awaitable, Callable, MutableMapping
from dataclasses import dataclass, field
from datetime import timedelta
from pathlib import Path
from typing import Any

from zethus.db import Jobs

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
        await _send_json(send, 404, {"error": "not found"})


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
