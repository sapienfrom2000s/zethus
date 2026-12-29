import logging
import os
from datetime import timedelta
from pathlib import Path

from fastapi import FastAPI

from zethus import __version__
from zethus.db import Jobs, open_db
from zethus.webhook_handler import DEFAULT_DEDUP_MINUTES, WebhookHandler

log = logging.getLogger(__name__)


def from_env() -> FastAPI:
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s %(message)s")
    token = os.environ.get("ZETHUS_WEBHOOK_TOKEN") or None
    if token is None:
        log.warning(
            "ZETHUS_WEBHOOK_TOKEN is not set: anyone who can reach this port can start a run."
        )
    minutes = int(os.environ.get("ZETHUS_DEDUP_MINUTES", DEFAULT_DEDUP_MINUTES))
    if minutes <= 0:
        raise SystemExit("ZETHUS_DEDUP_MINUTES must be a positive whole number")
    connection = open_db(os.environ.get("ZETHUS_DB_PATH", "zethus.sqlite3"))
    data_dir = Path(os.environ.get("ZETHUS_DATA_DIR", "data"))
    handler = WebhookHandler(
        Jobs(connection), connection, token, timedelta(minutes=minutes), data_dir
    )
    # Without openapi_url, there is no public /docs page.
    app = FastAPI(openapi_url=None)
    app.mount("/", handler)
    return app


app = from_env()


def main() -> None:
    steps = [
        "webhook receiver: built",
        "context fetch: built",
        "log queries: built (Loki only)",
        "LLM call: built",
        "reply in the server log: built",
    ]
    print(f"zethus {__version__}: pipeline status")
    for step in steps:
        print(f"  - {step}")


if __name__ == "__main__":
    main()
