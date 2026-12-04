import logging
import os
from datetime import timedelta

from zethus.receiver import DEFAULT_DEDUP_MINUTES, Receiver
from zethus.runlog import open_run_log

log = logging.getLogger(__name__)


def from_env() -> Receiver:
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s %(message)s")
    token = os.environ.get("ZETHUS_WEBHOOK_TOKEN") or None
    if token is None:
        log.warning(
            "ZETHUS_WEBHOOK_TOKEN is not set: anyone who can reach this port can start a run."
        )
    minutes = int(os.environ.get("ZETHUS_DEDUP_MINUTES", DEFAULT_DEDUP_MINUTES))
    if minutes <= 0:
        raise SystemExit("ZETHUS_DEDUP_MINUTES must be a positive whole number")
    run_log = open_run_log(os.environ.get("ZETHUS_DB_PATH", "zethus.sqlite3"))
    return Receiver(run_log, token, timedelta(minutes=minutes))


app = from_env()
