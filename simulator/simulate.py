#!/usr/bin/env python3
"""Synthetic multi-sensor telemetry generator for Sentinel-Grid.

Emits readings to the ingestion service's POST /ingest endpoint at a
configurable rate, with injectable burstiness (batches of readings sent at
once) and simulated dropout (a reading fails to send and is retried on the
next tick) -- modeling the unreliable field links the ingestion service is
built to tolerate.
"""

import argparse
import random
import time
from datetime import UTC, datetime

import requests

SENSOR_TYPE_PROFILES = {
    "power": {"unit": "W", "baseline": 500, "noise": 20},
    "thermal": {"unit": "C", "baseline": 35, "noise": 3},
    "rf": {"unit": "dBm", "baseline": -60, "noise": 5},
    "environmental": {"unit": "%RH", "baseline": 45, "noise": 8},
}


def build_sensors(count: int) -> list[dict]:
    types = list(SENSOR_TYPE_PROFILES)
    return [
        {"sensor_id": f"sensor-{i:03d}", "sensor_type": types[i % len(types)]} for i in range(count)
    ]


def make_reading(sensor: dict, reading_time: datetime) -> dict:
    profile = SENSOR_TYPE_PROFILES[sensor["sensor_type"]]
    value = profile["baseline"] + random.gauss(0, profile["noise"])
    return {
        "sensor_id": sensor["sensor_id"],
        "sensor_type": sensor["sensor_type"],
        "reading_time": reading_time.isoformat(),
        "value": round(value, 3),
        "unit": profile["unit"],
    }


def send(url: str, payload: dict, timeout: float = 5.0) -> bool:
    try:
        resp = requests.post(url, json=payload, timeout=timeout)
        resp.raise_for_status()
        return True
    except requests.RequestException as exc:
        print(f"  [send failed: {exc}]")
        return False


def run(args: argparse.Namespace) -> None:
    sensors = build_sensors(args.sensors)
    pending_retries: list[dict] = []
    start = time.monotonic()
    tick = 0

    while args.duration is None or (time.monotonic() - start) < args.duration:
        tick += 1
        now = datetime.now(UTC)
        batch = list(pending_retries)
        pending_retries = []

        for sensor in sensors:
            if random.random() > args.rate:
                continue
            batch.append(make_reading(sensor, now))
            if random.random() < args.burst_probability:
                # simulate a burst: this sensor also flushes a small backlog
                batch.extend(make_reading(sensor, now) for _ in range(random.randint(2, 5)))

        sent = 0
        for reading in batch:
            if random.random() < args.dropout_probability:
                print(
                    f"  [dropout] {reading['sensor_id']} @ {reading['reading_time']} -- will retry"
                )
                pending_retries.append(reading)
                continue
            if send(args.url, reading):
                sent += 1
            else:
                pending_retries.append(reading)

        print(f"tick {tick}: sent {sent}, retrying {len(pending_retries)}")
        time.sleep(args.interval)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--url", default="http://localhost:8001/ingest")
    parser.add_argument("--sensors", type=int, default=10)
    parser.add_argument("--interval", type=float, default=2.0, help="seconds between ticks")
    parser.add_argument(
        "--rate", type=float, default=0.9, help="probability a sensor emits each tick"
    )
    parser.add_argument("--burst-probability", type=float, default=0.05)
    parser.add_argument("--dropout-probability", type=float, default=0.1)
    parser.add_argument(
        "--duration", type=float, default=None, help="seconds to run; omit to run forever"
    )
    parser.add_argument("--seed", type=int, default=None)
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    if args.seed is not None:
        random.seed(args.seed)
    try:
        run(args)
    except KeyboardInterrupt:
        print("\nstopped")


if __name__ == "__main__":
    main()
