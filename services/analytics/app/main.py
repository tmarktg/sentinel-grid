"""Analytics engine entrypoint.

Sprint 2 will implement rolling-window statistics, anomaly detection, and
alert generation here. For now this is a placeholder worker loop so the
service has a real container to run in Docker Compose.
"""

import time


def run() -> None:
    while True:
        print("analytics: placeholder tick")
        time.sleep(30)


if __name__ == "__main__":
    run()
