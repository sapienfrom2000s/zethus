import json
import os
from datetime import UTC, datetime, timedelta
from typing import Any

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncEngine, create_async_engine

from zethus.alertmanager.alerts import Alert

PENDING = "pending"
RUNNING = "running"
DONE = "done"
FAILED = "failed"


class Jobs:
    def __init__(self, engine: AsyncEngine) -> None:
        self._engine = engine

    async def insert_pending(self, alert: Alert, now: datetime, window: timedelta) -> int | None:
        """Return None when the same alert already came within the window."""
        values = {
            "status": PENDING,
            "key": alert.dedup_key(),
            "alert": json.dumps(alert.to_json()),
            "raw": json.dumps(alert.raw),
            "now": now.isoformat(),
            "since": (now - window).isoformat(),
        }
        async with self._engine.begin() as conn:
            # Two Zethus servers can get the same alert at the same time. The second one waits
            # here until the first one has added its job. SQLite does not need this lock.
            if conn.dialect.name == "postgresql":
                lock = text("SELECT pg_advisory_xact_lock(hashtextextended(:key, 0))")
                await conn.execute(lock, {"key": alert.dedup_key()})
            result = await conn.execute(
                text(
                    "INSERT INTO jobs (status, dedup_key, alert, raw_payload, received_at)"
                    " SELECT :status, :key, :alert, :raw, :now WHERE NOT EXISTS"
                    " (SELECT 1 FROM jobs WHERE dedup_key = :key AND received_at >= :since)"
                    " RETURNING id"
                ),
                values,
            )
            row = result.first()
        return int(row.id) if row else None

    async def take_pending(self) -> list[int]:
        """Mark all pending jobs as running, and return their ids."""
        async with self._engine.begin() as conn:
            rows = await conn.execute(
                text("UPDATE jobs SET status = :running WHERE status = :pending RETURNING id"),
                {"running": RUNNING, "pending": PENDING},
            )
            return sorted(int(row.id) for row in rows)

    async def get_alert(self, job_id: int) -> dict[str, str]:
        async with self._engine.begin() as conn:
            result = await conn.execute(
                text("SELECT alert FROM jobs WHERE id = :id"), {"id": job_id}
            )
            row = result.first()
        if row is None:
            raise ValueError(f"no job with id {job_id}")
        alert = json.loads(row.alert)
        if not isinstance(alert, dict):
            raise ValueError(f"job {job_id} has a bad alert")
        return alert

    async def list_jobs(self) -> list[dict[str, Any]]:
        """All jobs, newest first."""
        async with self._engine.begin() as conn:
            rows = await conn.execute(
                text("SELECT id, received_at, status, alert FROM jobs ORDER BY id DESC")
            )
        jobs = []
        for job_id, received_at, status, alert_json in rows:
            alert = json.loads(alert_json)
            jobs.append(
                {
                    "id": job_id,
                    "received_at": received_at,
                    "service": alert["service"],
                    "alert_name": alert["alert_name"],
                    "severity": alert["severity"],
                    "status": status,
                }
            )
        return jobs

    async def get_job(self, job_id: int) -> dict[str, Any] | None:
        async with self._engine.begin() as conn:
            result = await conn.execute(
                text(
                    "SELECT received_at, status, alert, reply, stop_reason"
                    " FROM jobs WHERE id = :id"
                ),
                {"id": job_id},
            )
            row = result.first()
        if row is None:
            return None
        received_at, status, alert, reply, stop_reason = row
        return {
            "id": job_id,
            "received_at": received_at,
            "status": status,
            "alert": json.loads(alert),
            "reply": json.loads(reply) if reply else None,
            "stop_reason": stop_reason,
        }

    async def save_job_result(self, job_id: int, reply: str, stop_reason: str) -> None:
        await self._end_job(job_id, DONE, reply, stop_reason)

    async def mark_job_failed(self, job_id: int, error: str, stop_reason: str) -> None:
        await self._end_job(job_id, FAILED, json.dumps({"error": error}), stop_reason)

    async def _end_job(self, job_id: int, status: str, reply: str, stop_reason: str) -> None:
        async with self._engine.begin() as conn:
            await conn.execute(
                text(
                    "UPDATE jobs SET status = :status, reply = :reply, stop_reason = :stop_reason"
                    " WHERE id = :id"
                ),
                {"status": status, "reply": reply, "stop_reason": stop_reason, "id": job_id},
            )


class Messages:
    """The messages of one job."""

    def __init__(self, engine: AsyncEngine, job_id: int) -> None:
        self._engine = engine
        self._job_id = job_id

    async def add_message(self, turn: int, message: dict[str, Any]) -> None:
        values = {
            "job_id": self._job_id,
            "turn": turn,
            "role": message["role"],
            "content": json.dumps(message),
            "now": datetime.now(UTC).isoformat(),
        }
        async with self._engine.begin() as conn:
            await conn.execute(
                text(
                    "INSERT INTO messages (job_id, turn, role, content, created_at)"
                    " VALUES (:job_id, :turn, :role, :content, :now)"
                ),
                values,
            )

    async def list_messages(self) -> list[dict[str, Any]]:
        """All messages of the job, in order, with only the parts that a person reads."""
        async with self._engine.begin() as conn:
            rows = await conn.execute(
                text("SELECT id, turn, content FROM messages WHERE job_id = :job_id ORDER BY id"),
                {"job_id": self._job_id},
            )
        messages = []
        for message_id, turn, content in rows:
            message = json.loads(content)
            content_text = message.get("content")
            tool_calls = []
            for call in message.get("tool_calls") or []:
                function = call["function"]
                tool_calls.append(
                    {"name": function["name"], "arguments": str(function["arguments"])}
                )
            messages.append(
                {
                    "id": message_id,
                    "turn": turn,
                    "role": message["role"],
                    "text": content_text if isinstance(content_text, str) else "",
                    "tool_calls": tool_calls,
                }
            )
        return messages


def open_db() -> AsyncEngine:
    """Use Postgres when ZETHUS_DATABASE_URL is set, and the SQLite file when it is not."""
    url = os.environ.get("ZETHUS_DATABASE_URL")
    if not url:
        url = "sqlite+aiosqlite:///" + os.environ.get("ZETHUS_DB_PATH", "zethus.sqlite3")
    return create_async_engine(url)
