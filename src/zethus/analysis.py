from datetime import UTC, datetime, timedelta

from sqlalchemy.ext.asyncio import AsyncEngine

from zethus.context import fetch_context
from zethus.llm import LLMResult, ask_llm, build_prompt
from zethus.messages import Messages
from zethus.queries import LogQuery, query_logs
from zethus.system_prompt import fetch_setup_notes

FIRST_WINDOW = timedelta(hours=6)


async def analyze(
    alert: dict[str, str],
    engine: AsyncEngine,
    messages: Messages,
    now: datetime | None = None,
) -> LLMResult:
    """Run the whole analysis for one alert and return what the LLM said."""
    now = now or datetime.now(UTC)
    context = await fetch_context(alert["service"], engine)
    first_query = LogQuery(alert["service"], now - FIRST_WINDOW, now)
    logs = await query_logs(first_query, engine)
    prompt = build_prompt(alert, context, logs)
    setup_notes = await fetch_setup_notes(engine)
    return await ask_llm(prompt, engine, messages, setup_notes)
