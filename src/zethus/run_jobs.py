import asyncio
import json
import logging
from pathlib import Path

from sqlalchemy.ext.asyncio import AsyncEngine

from zethus.analysis import analyze
from zethus.jobs import Jobs
from zethus.messages import Messages

log = logging.getLogger(__name__)


async def start_pending_jobs(jobs: Jobs, engine: AsyncEngine, data_dir: Path) -> None:
    for job_id in await jobs.take_pending():
        asyncio.create_task(_run_job(job_id, jobs, engine, data_dir))


async def _run_job(job_id: int, jobs: Jobs, engine: AsyncEngine, data_dir: Path) -> None:
    alert = await jobs.get_alert(job_id)
    log.info("job %d started: %s", job_id, alert.get("service"))
    try:
        messages = Messages(engine, job_id)
        result = await analyze(alert, data_dir, messages)
    except Exception as error:
        log.exception("job %d failed", job_id)
        await jobs.mark_job_failed(job_id, f"{type(error).__name__}: {error}", "error")
        return
    if result["reply"] is None:
        log.error("job %d failed: %s", job_id, result["error"])
        await jobs.mark_job_failed(job_id, result["error"], result["stop_reason"])
        return
    await jobs.save_job_result(job_id, json.dumps(result["reply"]), result["stop_reason"])
    log.info("job %d done\n%s", job_id, reply_text(alert, result["reply"]))


def reply_text(alert: dict[str, str], reply: dict[str, object]) -> str:
    lines = [
        f"{alert.get('service')} / {alert.get('alert_name')} ({alert.get('severity')})",
        str(alert.get("description", "")),
        f"Hypothesis: {reply['hypothesis']}",
        "Evidence:",
    ]
    evidence = reply["evidence"]
    if isinstance(evidence, list):
        for item in evidence:
            lines.append(f"  > {item}")
    lines.append(f"Confidence: {reply['confidence']} / 100")
    lines.append(f"Next step: {reply['next_step']}")
    return "\n".join(lines)
