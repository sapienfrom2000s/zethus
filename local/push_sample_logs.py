"""Push the sample log lines into local Loki. Run after `docker compose up -d`."""

import json
import sys
import time
import urllib.request
from pathlib import Path

LOKI_URL = "http://localhost:3100"
LOG_DIR = Path(__file__).resolve().parent / "sample_logs"
# The first line is this many seconds old. Each next line is one second later.
FIRST_LINE_AGE_SECONDS = 15 * 60


def main() -> None:
    path = LOG_DIR / "web-bff.log"
    lines = path.read_text().splitlines()

    first_ns = (time.time() - FIRST_LINE_AGE_SECONDS) * 1_000_000_000
    values = [[str(int(first_ns + i * 1_000_000_000)), line] for i, line in enumerate(lines)]
    body = json.dumps(
        {"streams": [{"stream": {"service": "web-bff"}, "values": values}]}
    ).encode()

    request = urllib.request.Request(
        f"{LOKI_URL}/loki/api/v1/push",
        data=body,
        headers={"Content-Type": "application/json"},
    )
    with urllib.request.urlopen(request, timeout=10) as response:
        print("pushed", len(lines), "lines, Loki answered", response.status)


if __name__ == "__main__":
    try:
        main()
    except OSError as error:
        print("could not reach Loki:", error)
        print("start it first with: docker compose up -d")
        sys.exit(1)
