import json
import sqlite3
from datetime import datetime, timedelta

from zethus.alertmanager.alerts import Alert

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
    reply TEXT NOT NULL DEFAULT ''
);
CREATE INDEX IF NOT EXISTS jobs_dedup ON jobs (dedup_key, received_at);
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

    def save_result(self, job_id: int, prompt: str, reply: str) -> None:
        self._conn.execute(
            "UPDATE jobs SET status = ?, prompt = ?, reply = ? WHERE id = ?",
            (DONE, prompt, reply, job_id),
        )
        self._conn.commit()

    def mark_failed(self, job_id: int, reason: str, prompt: str = "") -> None:
        self._conn.execute(
            "UPDATE jobs SET status = ?, prompt = ?, reply = ? WHERE id = ?",
            (FAILED, prompt, json.dumps({"error": reason}), job_id),
        )
        self._conn.commit()

    def count(self) -> int:
        row = self._conn.execute("SELECT COUNT(*) FROM jobs").fetchone()
        return int(row[0])


def open_db(path: str) -> Jobs:
    connection = sqlite3.connect(path)
    connection.executescript(SCHEMA)
    _add_new_columns(connection)
    return Jobs(connection)


def _add_new_columns(connection: sqlite3.Connection) -> None:
    """Add columns that a database made by an older version does not have."""
    existing = []
    for row in connection.execute("PRAGMA table_info(jobs)"):
        existing.append(row[1])
    for column in ("prompt", "reply"):
        if column not in existing:
            connection.execute(f"ALTER TABLE jobs ADD COLUMN {column} TEXT NOT NULL DEFAULT ''")
    connection.commit()
