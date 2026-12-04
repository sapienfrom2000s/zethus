import json
import sqlite3
from datetime import datetime, timedelta
from typing import Any

from zethus.alerts import Alert

PENDING = "pending"

SCHEMA = """
CREATE TABLE IF NOT EXISTS run (
    id INTEGER PRIMARY KEY,
    status TEXT NOT NULL,
    dedup_key TEXT NOT NULL,
    alert TEXT NOT NULL,
    raw_payload TEXT NOT NULL,
    received_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS run_dedup ON run (dedup_key, received_at);
"""


class RunLog:
    def __init__(self, connection: sqlite3.Connection) -> None:
        self._conn = connection

    def is_duplicate(self, alert: Alert, now: datetime, window: timedelta) -> bool:
        since = (now - window).isoformat()
        row = self._conn.execute(
            "SELECT 1 FROM run WHERE dedup_key = ? AND received_at >= ? LIMIT 1",
            (alert.dedup_key, since),
        ).fetchone()
        return row is not None

    def insert_pending(self, alert: Alert, raw_alert: dict[str, Any], now: datetime) -> int:
        cursor = self._conn.execute(
            "INSERT INTO run (status, dedup_key, alert, raw_payload, received_at)"
            " VALUES (?, ?, ?, ?, ?)",
            (
                PENDING,
                alert.dedup_key,
                json.dumps(alert.to_json()),
                json.dumps(raw_alert),
                now.isoformat(),
            ),
        )
        self._conn.commit()
        run_id = cursor.lastrowid
        assert run_id is not None
        return run_id

    def count(self) -> int:
        row = self._conn.execute("SELECT COUNT(*) FROM run").fetchone()
        return int(row[0])


def open_run_log(path: str) -> RunLog:
    connection = sqlite3.connect(path)
    connection.executescript(SCHEMA)
    return RunLog(connection)
