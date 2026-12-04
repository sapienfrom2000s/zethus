"""Webhook receiver: a webhook in, one pending run-log row out.

The handler does three things and answers 202 at once: normalize the alert,
dedup check, insert one pending row. It never investigates. The investigation
is a background task that is built in issues #8 to #12 (decision 0002).

Run it with `just run-receiver`.

This is a plain ASGI app (the interface the uvicorn server calls), with no
web framework. Every request goes through `Receiver.__call__`.
"""

import json
import logging
import os
import secrets
from collections.abc import Awaitable, Callable
from datetime import UTC, datetime, timedelta
from typing import Any

from zethus.alerts import InvalidPayload, normalize_alertmanager
from zethus.runlog import RunLog, open_run_log

log = logging.getLogger(__name__)

WEBHOOK_PATH = "/webhook/alertmanager"
DEFAULT_DEDUP_MINUTES = 15
# An Alertmanager payload is a few KB. Anything much larger is not an alert.
MAX_BODY_BYTES = 1_000_000

Scope = dict[str, Any]
Message = dict[str, Any]
Receive = Callable[[], Awaitable[Message]]
Send = Callable[[Message], Awaitable[None]]


class Receiver:
    def __init__(
        self,
        run_log: RunLog,
        webhook_token: str | None = None,
        dedup_window: timedelta = timedelta(minutes=DEFAULT_DEDUP_MINUTES),
    ) -> None:
        self._run_log = run_log
        self._webhook_token = webhook_token
        self._dedup_window = dedup_window

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        """Entry point the server calls for each request."""
        if scope["type"] != "http":
            return
        if (scope["method"], scope["path"]) != ("POST", WEBHOOK_PATH):
            await _send_json(send, 404, {"error": "not found"})
            return
        if not self._authorized(scope):
            await _send_json(send, 401, {"error": "unauthorized"})
            return

        body = await _read_body(receive)
        if body is None:
            await _send_json(send, 413, {"error": "body too large"})
            return
        try:
            payload = json.loads(body)
        except ValueError:
            await _send_json(send, 400, {"error": "body is not valid JSON"})
            return

        try:
            status, response = self.handle_alertmanager(payload)
        except InvalidPayload as e:
            await _send_json(send, 400, {"error": str(e)})
            return
        await _send_json(send, status, response)

    def handle_alertmanager(
        self, payload: object, now: datetime | None = None
    ) -> tuple[int, dict[str, int]]:
        """Normalize, dedup check, insert. No HTTP here, so tests call this directly.

        Returns the status code and the JSON body: how many alerts started a
        run, how many were duplicates, how many were skipped.
        """
        now = now or datetime.now(UTC)
        alerts, skipped = normalize_alertmanager(payload)
        response = {"accepted": 0, "duplicates": 0, "skipped": skipped}
        for alert, raw in alerts:
            if self._run_log.is_duplicate(alert, now, self._dedup_window):
                response["duplicates"] += 1
                log.info("duplicate alert, no new run: %s", alert.dedup_key)
                continue
            run_id = self._run_log.insert_pending(alert, raw, now)
            response["accepted"] += 1
            log.info("run %d pending: %s", run_id, json.dumps(alert.to_json()))
        return 202, response

    def _authorized(self, scope: Scope) -> bool:
        """With a token set, the request must send it as a bearer token.

        Without a token set, every request is allowed. Meant for local runs
        only (a warning is printed at startup, see `from_env`).
        """
        if self._webhook_token is None:
            return True
        expected = f"Bearer {self._webhook_token}".encode()
        for name, value in scope.get("headers", []):
            if name == b"authorization":
                return secrets.compare_digest(value, expected)
        return False


async def _read_body(receive: Receive) -> bytes | None:
    """The full request body, or None when it is larger than MAX_BODY_BYTES."""
    chunks = []
    size = 0
    while True:
        message = await receive()
        chunk = message.get("body", b"")
        size += len(chunk)
        if size > MAX_BODY_BYTES:
            return None
        chunks.append(chunk)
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


def from_env() -> Receiver:
    """Build the receiver from environment variables.

    ZETHUS_WEBHOOK_TOKEN   optional. When set, requests must send it as
                           `Authorization: Bearer <token>`.
    ZETHUS_DEDUP_MINUTES   optional, default 15. Same alert again within this
                           window gets no new run.
    ZETHUS_DB_PATH         optional, default zethus.sqlite3. The SQLite file.
    """
    # Print our own log lines (the normalized alert, duplicates) next to the
    # server's lines. Without this they are not shown.
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s %(message)s")
    token = os.environ.get("ZETHUS_WEBHOOK_TOKEN") or None
    if token is None:
        log.warning(
            "ZETHUS_WEBHOOK_TOKEN is not set: anyone who can reach this port can start a run."
        )
    minutes = int(os.environ.get("ZETHUS_DEDUP_MINUTES", DEFAULT_DEDUP_MINUTES))
    if minutes <= 0:
        raise SystemExit("ZETHUS_DEDUP_MINUTES must be a positive whole number")
    run_log = open_run_log(os.environ.get("ZETHUS_DB_PATH", "zethus.sqlite3"))
    return Receiver(run_log, token, timedelta(minutes=minutes))


app = from_env()
