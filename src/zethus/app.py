import logging
import os
from datetime import timedelta

from zethus import __version__
from zethus.db import open_db
from zethus.webhook_handler import DEFAULT_DEDUP_MINUTES, WebhookHandler

log = logging.getLogger(__name__)


def from_env() -> WebhookHandler:
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s %(message)s")
    token = os.environ.get("ZETHUS_WEBHOOK_TOKEN") or None
    if token is None:
        log.warning(
            "ZETHUS_WEBHOOK_TOKEN is not set: anyone who can reach this port can start a run."
        )
    minutes = int(os.environ.get("ZETHUS_DEDUP_MINUTES", DEFAULT_DEDUP_MINUTES))
    if minutes <= 0:
        raise SystemExit("ZETHUS_DEDUP_MINUTES must be a positive whole number")
    jobs = open_db(os.environ.get("ZETHUS_DB_PATH", "zethus.sqlite3"))
    return WebhookHandler(jobs, token, timedelta(minutes=minutes))


app = from_env()


def main() -> None:
    """Print the pipeline status until the later steps are built."""
    steps = [
        "webhook receiver: built (runs in just serve)",
        "context fetch: not built",
        "live queries: not built",
        "LLM call: not built",
        "Slack post: not built",
        "job table: not built",
    ]
    print(f"zethus {__version__} — pipeline not wired yet.")
    print("Planned steps (docs/mvp.md):")
    for step in steps:
        print(f"  - {step}")


if __name__ == "__main__":
    main()
