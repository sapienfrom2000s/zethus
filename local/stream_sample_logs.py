"""Keep adding sample log lines to local Loki until stopped with Ctrl+C.

Start it with `just stream-logs`. It reads local/sample_logs/web-bff.log, so a
change to that file is picked up on the next loop.
"""

import json
import sys
import time
import urllib.request
from pathlib import Path

LOKI_URL = "http://localhost:3100"
LOG_FILE = Path(__file__).resolve().parent / "sample_logs" / "web-bff.log"
SECONDS_BETWEEN_LINES = 3


def push(line: str) -> None:
    time_ns = str(int(time.time() * 1_000_000_000))
    body = json.dumps(
        {"streams": [{"stream": {"service": "web-bff"}, "values": [[time_ns, line]]}]}
    ).encode()
    request = urllib.request.Request(
        f"{LOKI_URL}/loki/api/v1/push",
        data=body,
        headers={"Content-Type": "application/json"},
    )
    with urllib.request.urlopen(request, timeout=10) as response:
        response.read()


def main() -> None:
    print("adding one line every", SECONDS_BETWEEN_LINES, "seconds. Stop with Ctrl+C.")
    position = 0
    while True:
        lines = LOG_FILE.read_text().splitlines()
        if not lines:
            print("no lines in", LOG_FILE)
            break
        try:
            push(lines[position % len(lines)])
        except OSError as error:
            print("could not reach Loki, trying again:", error)
        position += 1
        time.sleep(SECONDS_BETWEEN_LINES)


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print()
        print("stopped")
        sys.exit(0)
