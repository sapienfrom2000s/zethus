import sqlite3

from zethus.users import USERS_SCHEMA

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
