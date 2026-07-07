"""Analytics engine entrypoint.

Polls TimescaleDB on a fixed interval (see app/config.py) for each active
sensor's recent window, computes rolling stats, raises deduplicated
threshold/anomaly alerts, and publishes a fleet-health score to Redis. See
docs/adr/0004 for why this is a scheduled poll rather than streaming
on ingest.
"""

import time

from app.config import INTERVAL_SECONDS
from app.engine import run_cycle


def main() -> None:
    print(f"analytics: starting, interval={INTERVAL_SECONDS}s")
    while True:
        try:
            run_cycle()
        except Exception as exc:
            print(f"analytics: cycle failed: {exc}")
        time.sleep(INTERVAL_SECONDS)


if __name__ == "__main__":
    main()
