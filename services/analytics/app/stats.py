import statistics
from dataclasses import dataclass


@dataclass
class WindowStats:
    mean: float
    stdev: float
    latest: float
    z_score: float | None  # None when stdev is 0 (no variance to score against)


def compute_window_stats(values: list[float]) -> WindowStats | None:
    """Rolling-window mean/stdev/z-score of the most recent value.

    `values` must be ordered oldest-to-newest. Returns None if there's not
    enough data yet to form a meaningful window.
    """
    if len(values) < 2:
        return None

    latest = values[-1]
    mean = statistics.mean(values)
    stdev = statistics.pstdev(values)
    z_score = (latest - mean) / stdev if stdev > 0 else None

    return WindowStats(mean=mean, stdev=stdev, latest=latest, z_score=z_score)
