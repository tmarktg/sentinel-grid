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

from common.logging import configure_logging

logger = configure_logging("analytics")


def main() -> None:
    logger.info("starting", extra={"fields": {"interval_seconds": INTERVAL_SECONDS}})
    while True:
        try:
            run_cycle()
        except Exception:
            logger.exception("cycle failed")
        time.sleep(INTERVAL_SECONDS)


if __name__ == "__main__":
    main()
