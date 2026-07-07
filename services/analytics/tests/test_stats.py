from app.stats import compute_window_stats


def test_insufficient_data_returns_none():
    assert compute_window_stats([]) is None
    assert compute_window_stats([1.0]) is None


def test_constant_values_have_no_z_score():
    stats = compute_window_stats([10.0, 10.0, 10.0])
    assert stats is not None
    assert stats.mean == 10.0
    assert stats.stdev == 0.0
    assert stats.z_score is None


def test_outlier_produces_large_z_score():
    # A single extreme outlier's own contribution to the window's stdev caps
    # how large a z-score it can produce (z approaches sqrt(N-1) as the
    # outlier dominates) -- a wider baseline window is needed for the
    # outlier's z-score to clear typical anomaly thresholds (e.g. 3.0).
    baseline = [500.0, 505.0, 498.0, 502.0, 501.0, 499.0, 503.0, 497.0] * 3
    values = [*baseline, 5000.0]
    stats = compute_window_stats(values)
    assert stats is not None
    assert stats.latest == 5000.0
    assert stats.z_score is not None
    assert stats.z_score > 3.0


def test_z_score_sign_reflects_direction():
    high = compute_window_stats([10.0, 10.0, 10.0, 100.0])
    low = compute_window_stats([10.0, 10.0, 10.0, -100.0])
    assert high.z_score > 0
    assert low.z_score < 0
