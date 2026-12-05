import json
import sqlite3
from datetime import datetime, timedelta

from zethus.alertmanager.alerts import Alert

PENDING = "pending"

SCHEMA = """
CREATE TABLE IF NOT EXISTS jobs (
    id INTEGER PRIMARY KEY,
    status TEXT NOT NULL,
    dedup_key TEXT NOT NULL,
    alert TEXT NOT NULL,
    raw_payload TEXT NOT NULL,
    received_at TEXT NOT NULL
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

    def count(self) -> int:
        row = self._conn.execute("SELECT COUNT(*) FROM jobs").fetchone()
        return int(row[0])


def open_db(path: str) -> Jobs:
    connection = sqlite3.connect(path)
    connection.executescript(SCHEMA)
    return Jobs(connection)
