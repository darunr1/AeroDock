"""Shared, read-only alignment of recorded telemetry with simulator positions."""

from bisect import bisect_left
from math import hypot, isfinite


def join_truth(ticks, truth, case):
    """Nearest Gazebo sample within 100 ms. Never impute missing landing truth."""
    times = [float(t["sim_s"]) for t in truth]
    if (
        not times
        or not all(map(isfinite, times))
        or any(a >= b for a, b in zip(times, times[1:]))
    ):
        raise ValueError("missing or unordered ground truth")
    for row in ticks:
        t = float(row["sim_s"])
        i = bisect_left(times, t)
        j = min(
            (max(0, i - 1), min(i, len(times) - 1)), key=lambda j: abs(times[j] - t)
        )
        n = float(truth[j]["north_m"]) + case.start_n
        e = float(truth[j]["east_m"]) + case.start_e
        if abs(times[j] - t) > 0.1 or not isfinite(hypot(n, e)):
            n = e = float("nan")
        row.update(true_n_m=n, true_e_m=e, error_m=hypot(n, e))
