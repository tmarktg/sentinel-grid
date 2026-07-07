import os

INTERVAL_SECONDS = float(os.environ.get("ANALYTICS_INTERVAL_SECONDS", "15"))
WINDOW_SIZE = int(os.environ.get("ANALYTICS_WINDOW_SIZE", "20"))
WINDOW_MINUTES = float(os.environ.get("ANALYTICS_WINDOW_MINUTES", "30"))
Z_SCORE_THRESHOLD = float(os.environ.get("ANALYTICS_Z_SCORE_THRESHOLD", "3.0"))

# Absolute (min, max) bounds per sensor_type. A reading outside these bounds
# raises a "threshold" alert regardless of the sensor's own recent history.
# Values are chosen relative to the telemetry simulator's baseline/noise
# profiles (simulator/simulate.py) so normal simulated traffic stays inside
# them and an injected anomaly reliably breaches them.
THRESHOLD_BOUNDS: dict[str, tuple[float, float]] = {
    "power": (0.0, 900.0),
    "thermal": (-20.0, 70.0),
    "rf": (-100.0, -20.0),
    "environmental": (0.0, 95.0),
}
