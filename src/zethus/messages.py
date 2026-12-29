import json
import sqlite3
from datetime import UTC, datetime
from typing import Any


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
