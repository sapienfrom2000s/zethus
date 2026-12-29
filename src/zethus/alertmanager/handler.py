import json
import logging
from datetime import UTC, datetime, timedelta

from zethus.alertmanager.alerts import normalize_alert
from zethus.jobs import Jobs

log = logging.getLogger(__name__)


async def handler(
    payload: object,
    jobs: Jobs,
    dedup_window: timedelta,
    now: datetime | None = None,
) -> tuple[int, dict[str, int]]:
    now = now or datetime.now(UTC)
    alerts = normalize_alert(payload)
    response = {"accepted": 0, "duplicates": 0}
    for alert in alerts:
        job_id = await jobs.insert_pending(alert, now, dedup_window)
        if job_id is None:
            response["duplicates"] += 1
            log.info("duplicate alert, no new job: %s", alert.dedup_key())
            continue
        response["accepted"] += 1
        log.info("job %d pending: %s", job_id, json.dumps(alert.to_json()))
    return 202, response
