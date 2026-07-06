"""Simulates the inherited v1 collector.

This is what the client's existing system looked like before Sentinel-Grid:
a small script that opens a connection and INSERTs raw readings directly,
with no validation, no dedup, and no awareness that TimescaleDB exists
underneath it. Its job in this repo is to prove that the 0002 migration
(converting `readings` to a hypertable) doesn't break its insert shape.

Run against a migrated database:

    python -m db.legacy.v1_writer
"""

import random
from datetime import UTC, datetime

from sqlalchemy import text

from db.session import engine

SENSOR_TYPES = ["power", "thermal", "rf", "environmental"]


def write_one(sensor_id: str) -> None:
    with engine.begin() as conn:
        conn.execute(
            text(
                "INSERT INTO readings (sensor_id, sensor_type, reading_time, value, unit) "
                "VALUES (:sensor_id, :sensor_type, :reading_time, :value, :unit)"
            ),
            {
                "sensor_id": sensor_id,
                "sensor_type": random.choice(SENSOR_TYPES),
                "reading_time": datetime.now(UTC),
                "value": random.uniform(0, 100),
                "unit": "raw",
            },
        )


def main() -> None:
    for i in range(5):
        write_one(f"legacy-sensor-{i}")
    print("legacy v1 writer: inserted 5 readings")


if __name__ == "__main__":
    main()
