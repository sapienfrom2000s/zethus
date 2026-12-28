from datetime import UTC, datetime
from pathlib import Path

from zethus.context import fetch_context
from zethus.db import Messages
from zethus.llm import LLMResult, ask_llm, build_prompt
from zethus.queries import query_logs


async def analyze(
    alert: dict[str, str],
    data_dir: Path,
    messages: Messages,
    now: datetime | None = None,
) -> LLMResult:
    """Run the whole analysis for one alert and return what the LLM said."""
    now = now or datetime.now(UTC)
    context = fetch_context(alert["service"], data_dir)
    logs = await query_logs(alert["service"], data_dir, now)
    prompt = build_prompt(alert, context, logs)
    return await ask_llm(prompt, data_dir, now, messages)
