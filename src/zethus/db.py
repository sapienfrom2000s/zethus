import json
import sqlite3
from datetime import UTC, datetime, timedelta
from typing import Any

from zethus.alertmanager.alerts import Alert
from zethus.users import USERS_SCHEMA

PENDING = "pending"
RUNNING = "running"
DONE = "done"
FAILED = "failed"

SCHEMA = """
CREATE TABLE IF NOT EXISTS jobs (
    id INTEGER PRIMARY KEY,
    status TEXT NOT NULL,
    dedup_key TEXT NOT NULL,
    alert TEXT NOT NULL,
    raw_payload TEXT NOT NULL,
    received_at TEXT NOT NULL,
    prompt TEXT NOT NULL DEFAULT '',
    reply TEXT NOT NULL DEFAULT '',
    stop_reason TEXT NOT NULL DEFAULT ''
);
CREATE INDEX IF NOT EXISTS jobs_dedup ON jobs (dedup_key, received_at);
CREATE TABLE IF NOT EXISTS messages (
    id INTEGER PRIMARY KEY,
    job_id INTEGER NOT NULL REFERENCES jobs (id),
    turn INTEGER NOT NULL,
    role TEXT NOT NULL,
    content TEXT NOT NULL,
    created_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS messages_job ON messages (job_id, id);
"""


class Jobs:
    def __init__(self, connection: sqlite3.Connection) -> None:
        self._conn = connection

    def insert_pending(self, alert: Alert, now: datetime, window: timedelta) -> int | None:
        since = (now - window).isoformat()
        duplicate = self._conn.execute(
            "SELECT 1 FROM jobs WHERE dedup_key = ? AND received_at >= ? LIMIT 1",
            (alert.dedup_key(), since),
        ).fetchone()
        if duplicate is not None:
            return None
        cursor = self._conn.execute(
            "INSERT INTO jobs (status, dedup_key, alert, raw_payload, received_at)"
            " VALUES (?, ?, ?, ?, ?)",
            (
                PENDING,
                alert.dedup_key(),
                json.dumps(alert.to_json()),
                json.dumps(alert.raw),
                now.isoformat(),
            ),
        )
        self._conn.commit()
        job_id = cursor.lastrowid
        assert job_id is not None
        return job_id

    def pending_ids(self) -> list[int]:
        rows = self._conn.execute("SELECT id FROM jobs WHERE status = ? ORDER BY id", (PENDING,))
        return [int(row[0]) for row in rows]

    def set_status(self, job_id: int, status: str) -> None:
        self._conn.execute("UPDATE jobs SET status = ? WHERE id = ?", (status, job_id))
        self._conn.commit()

    def get_alert(self, job_id: int) -> dict[str, str]:
        row = self._conn.execute("SELECT alert FROM jobs WHERE id = ?", (job_id,)).fetchone()
        if row is None:
            raise ValueError(f"no job with id {job_id}")
        alert = json.loads(row[0])
        if not isinstance(alert, dict):
            raise ValueError(f"job {job_id} has a bad alert")
        return alert

    def list_jobs(self) -> list[dict[str, Any]]:
        """All jobs, newest first."""
        rows = self._conn.execute(
            "SELECT id, received_at, status, alert FROM jobs ORDER BY id DESC"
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

    def get_job(self, job_id: int) -> dict[str, Any] | None:
        row = self._conn.execute(
            "SELECT received_at, status, alert, reply, stop_reason FROM jobs WHERE id = ?",
            (job_id,),
        ).fetchone()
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

    def save_job_result(self, job_id: int, reply: str, stop_reason: str) -> None:
        self._conn.execute(
            "UPDATE jobs SET status = ?, reply = ?, stop_reason = ? WHERE id = ?",
            (DONE, reply, stop_reason, job_id),
        )
        self._conn.commit()

    def mark_job_failed(self, job_id: int, error: str, stop_reason: str) -> None:
        self._conn.execute(
            "UPDATE jobs SET status = ?, reply = ?, stop_reason = ? WHERE id = ?",
            (FAILED, json.dumps({"error": error}), stop_reason, job_id),
        )
        self._conn.commit()

    def count(self) -> int:
        row = self._conn.execute("SELECT COUNT(*) FROM jobs").fetchone()
        return int(row[0])


class Messages:
    """The messages of one job."""

    def __init__(self, connection: sqlite3.Connection, job_id: int) -> None:
        self._conn = connection
        self._job_id = job_id

    def add_message(self, turn: int, message: dict[str, Any]) -> None:
        now = datetime.now(UTC).isoformat()
        self._conn.execute(
            "INSERT INTO messages (job_id, turn, role, content, created_at)"
            " VALUES (?, ?, ?, ?, ?)",
            (self._job_id, turn, message["role"], json.dumps(message), now),
        )
        self._conn.commit()

    def list_messages(self) -> list[dict[str, Any]]:
        """All messages of the job, in order, with only the parts that a person reads."""
        rows = self._conn.execute(
            "SELECT id, turn, content FROM messages WHERE job_id = ? ORDER BY id", (self._job_id,)
        )
        messages = []
        for message_id, turn, content in rows:
            message = json.loads(content)
            text = message.get("content")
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
                    "text": text if isinstance(text, str) else "",
                    "tool_calls": tool_calls,
                }
            )
        return messages


def open_db(path: str) -> sqlite3.Connection:
    connection = sqlite3.connect(path)
    connection.executescript(SCHEMA + USERS_SCHEMA)
    _add_new_columns(connection)
    return connection


def _add_new_columns(connection: sqlite3.Connection) -> None:
    """Add columns that a database made by an older version does not have."""
    existing = []
    for row in connection.execute("PRAGMA table_info(jobs)"):
        existing.append(row[1])
    for column in ("prompt", "reply", "stop_reason"):
        if column not in existing:
            connection.execute(f"ALTER TABLE jobs ADD COLUMN {column} TEXT NOT NULL DEFAULT ''")
    connection.commit()
