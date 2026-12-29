import json
import sqlite3
from datetime import datetime, timedelta
from typing import Any

from zethus.alertmanager.alerts import Alert

PENDING = "pending"
RUNNING = "running"
DONE = "done"
FAILED = "failed"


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
