from datetime import UTC, datetime, timedelta
from pathlib import Path

from zethus.context import fetch_context
from zethus.llm import LLMResult, ask_llm, build_prompt
from zethus.messages import Messages
from zethus.queries import LogQuery, query_logs

FIRST_WINDOW = timedelta(hours=6)


async def analyze(
    alert: dict[str, str],
    data_dir: Path,
    messages: Messages,
    now: datetime | None = None,
) -> LLMResult:
    """Run the whole analysis for one alert and return what the LLM said."""
    now = now or datetime.now(UTC)
    context = fetch_context(alert["service"], data_dir)
    first_query = LogQuery(alert["service"], now - FIRST_WINDOW, now)
    logs = await query_logs(first_query, data_dir)
    prompt = build_prompt(alert, context, logs)
    return await ask_llm(prompt, data_dir, messages)
