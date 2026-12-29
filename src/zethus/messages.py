import json
from datetime import UTC, datetime
from typing import Any

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncEngine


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
