from datetime import UTC, datetime
from pathlib import Path

from zethus.context import fetch_context
from zethus.llm import LLMResult, ask_llm
from zethus.queries import query_logs


async def analyze(alert: dict[str, str], data_dir: Path, now: datetime | None = None) -> LLMResult:
    """Run the whole analysis for one alert and return what the LLM said."""
    now = now or datetime.now(UTC)
    context = fetch_context(alert["service"], data_dir)
    logs = await query_logs(alert["service"], data_dir, now)
    return await ask_llm(alert, context, logs)
