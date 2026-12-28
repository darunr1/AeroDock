"""Optional wall-clock probes and per-attempt timing summaries."""

import argparse
import csv
from functools import wraps
import json
from math import isfinite
import os
from pathlib import Path
import platform
from time import get_clock_info, perf_counter_ns

import cv2
import numpy as np


def host():
    """Record the measurement host, never the later analysis host."""
    cpu = platform.processor() or None
    try:
        for line in Path("/proc/cpuinfo").read_text().splitlines():
            if line.startswith("model name"):
                cpu = line.partition(":")[2].strip()
                break
    except OSError:
        pass
    return dict(
        platform=platform.platform(),
        machine=platform.machine(),
        cpu=cpu,
        logical_cpus=os.cpu_count(),
        software_rendering=os.getenv("LIBGL_ALWAYS_SOFTWARE") == "1",
        python=platform.python_version(),
        numpy=np.__version__,
        opencv=cv2.__version__,
        opencv_threads=cv2.getNumThreads(),
        timer=get_clock_info("perf_counter").implementation,
        timer_resolution_s=get_clock_info("perf_counter").resolution,
    )


class Profile:
    """Keep only timestamps and durations in memory. No image copies or hot-path I/O."""

    def __init__(self):
        self.detection_ms = []
        self.supervisor_ms = []
        self.frame_wall_s = []
        self.frame_sim_s = []

    def frame(self, stamp_s):
        self.frame_wall_s.append(perf_counter_ns() / 1e9)
        self.frame_sim_s.append(stamp_s)

    @staticmethod
    def timed(function, durations):
        @wraps(function)
        def measure(*args, **kwargs):
            start = perf_counter_ns()
            try:
                return function(*args, **kwargs)
            finally:
                durations.append((perf_counter_ns() - start) / 1e6)

        return measure

    def save(self, directory):
        # Measure a wrapped no-op after the attempt. This is a timer floor,
        # not the cost of recording, allocation or scheduler interference.
        floor = []
        noop = self.timed(lambda: None, floor)
        for _ in range(1000):
            noop()
        payload = dict(host=host(), probe_floor=stats(floor, "wall"), **vars(self))
        with (directory / "profile.json").open("x") as f:
            json.dump(payload, f, allow_nan=False)


def number(value):
    if isinstance(value, bool):
        return None
    try:
        x = float(value)
    except (TypeError, ValueError, OverflowError):
        return None
    return x if isfinite(x) and x >= 0 else None


def stats(samples, clock):
    """Durations in ms. Keep unavailable metrics and rejected sample counts."""
    data = [v for sample in samples if (v := number(sample)) is not None]
    quantiles = (
        np.percentile(data, [50, 95, 99], method="linear").tolist()
        if data
        else [None] * 3
    )
    return dict(
        clock=clock,
        n=len(data),
        missing_or_invalid=len(samples) - len(data),
        p50_ms=quantiles[0],
        p95_ms=quantiles[1],
        p99_ms=quantiles[2],
    )


def delta(end, start, *, interval=False):
    end, start = number(end), number(start)
    if end is None or start is None or end < start or (interval and end == start):
        return None
    return (end - start) * 1000


def intervals(times, clock):
    # Keep original order. Never bridge a missing timestamp or sort a clock reset.
    return stats([delta(b, a, interval=True) for a, b in zip(times, times[1:])], clock)


def summarize(ticks, frames, profile):
    guided = [r for r in ticks if r.get("guided") in (1, "1")]
    metrics = {
        "detection": stats(profile.get("detection_ms", []), "wall"),
        "supervisor": stats(profile.get("supervisor_ms", []), "wall"),
        "update_wall": intervals([r.get("wall_s") for r in ticks], "wall"),
        "update_sim": intervals([r.get("sim_s") for r in ticks], "sim"),
        "frame_delivery": intervals(profile.get("frame_wall_s", []), "wall"),
        "frame_source": intervals(profile.get("frame_sim_s", []), "sim"),
        "observation_age": stats(
            [delta(r.get("sim_s"), r.get("stamp_s")) for r in guided], "sim"
        ),
        "saved_frame_spacing": intervals([r.get("image_sim_s") for r in frames], "sim"),
        "saved_frame_age": stats(
            [delta(r.get("tick_sim_s"), r.get("image_sim_s")) for r in frames], "sim"
        ),
    }
    return dict(
        host=profile.get("host"),
        probe_floor=profile.get("probe_floor"),
        ticks=len(ticks),
        guided_ticks=len(guided),
        saved_frames=len(frames),
        metrics=metrics,
        unavailable=[name for name, value in metrics.items() if not value["n"]],
    )


def read_rows(path):
    with path.open(newline="") as f:
        return list(csv.DictReader(f))


def analyze(directory):
    """Read one SITL attempt, including older logs without optional probes."""
    log = directory / "ticks.csv"
    capture = directory / "frames.csv"
    timing = directory / "profile.json"
    missing = [p.name for p in (log, capture, timing) if not p.is_file()]
    if len(missing) == 3 and not (directory / "attempt.json").is_file():
        raise FileNotFoundError(f"No attempt or timing logs in {directory}")
    ticks = read_rows(log) if log.is_file() else []
    frames = read_rows(capture) if capture.is_file() else []
    profile = json.loads(timing.read_text()) if timing.is_file() else {}
    return dict(missing_inputs=missing, **summarize(ticks, frames, profile))


def offline(case, directory):
    from .offline import run_trial

    profile = Profile()
    outcome = run_trial(case, directory, profile=profile)
    profile.save(directory)
    ticks = read_rows(directory / f"{case.name}.csv")
    report = summarize(ticks, [], json.loads((directory / "profile.json").read_text()))
    return dict(outcome=outcome, **report)


def main():
    from .offline import SCENARIOS

    parser = argparse.ArgumentParser(description=__doc__)
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument(
        "--attempt", type=Path, help="SITL directory containing ticks.csv"
    )
    source.add_argument("--offline", choices=[c.name for c in SCENARIOS])
    parser.add_argument(
        "--output", required=True, type=Path, help="New output directory"
    )
    args = parser.parse_args()
    if args.attempt is not None:
        try:
            report = analyze(args.attempt)
        except (OSError, ValueError) as exc:
            parser.error(str(exc))
        report.update(source="sitl", attempt=str(args.attempt))
        args.output.mkdir(parents=True)
    else:
        args.output.mkdir(parents=True)
        cv2.setNumThreads(1)
        case = next(c for c in SCENARIOS if c.name == args.offline)
        report = offline(case, args.output)
        report.update(source="offline", scenario=case.name)
    data = json.dumps(report, allow_nan=False, indent=2)
    (args.output / "timing.json").write_text(data + "\n")
    print(data)
    return int("outcome" in report and not report["outcome"]["passed"])


if __name__ == "__main__":
    raise SystemExit(main())
