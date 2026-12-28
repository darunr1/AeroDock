"""Seeded stress test of the offline image loop. No PX4 or aircraft data."""

import argparse
from collections import Counter
import csv
from dataclasses import asdict, dataclass, replace
import json
from math import hypot, isfinite, sqrt
from pathlib import Path
from random import Random

import cv2
import numpy as np

from .mission import Config, Mission, Phase
from .offline import STARTS, advance, render
from .vision import Camera, detect

GUIDED = {Phase.ACQUIRE, Phase.ALIGN, Phase.DESCEND, Phase.RECOVER}
PERIOD_MS = 50
RADIUS_M = 0.25


@dataclass(frozen=True)
class Variation:
    seed: int
    start_n_m: float
    start_e_m: float
    noise_m: float
    drop_probability: float
    jitter_ms: int

    def __post_init__(self):
        if not all(map(isfinite, (self.start_n_m, self.start_e_m, self.noise_m))):
            raise ValueError("nonfinite position or noise")
        if self.noise_m < 0 or not 0 <= self.drop_probability <= 1:
            raise ValueError("invalid noise or drop probability")
        if type(self.jitter_ms) is not int or not 0 <= self.jitter_ms < PERIOD_MS:
            raise ValueError("jitter must keep intervals positive")

    @classmethod
    def sample(cls, seed):
        rng = Random(seed)
        return cls(
            seed,
            *rng.choice(STARTS),
            rng.randint(5, 35) / 1000,
            rng.randint(1, 20) / 100,
            rng.randint(1, 10),
        )


def perturb(obs, bound, rng):
    """Add independent bounded errors to a decoded pose. Never invent a tag."""
    if obs is None:
        return None
    return replace(
        obs,
        north=obs.north + rng.uniform(-bound, bound),
        east=obs.east + rng.uniform(-bound, bound),
        depth=obs.depth + rng.uniform(-bound, bound),
    )


def classify(phase, previous, now, timeout, error):
    if phase == Phase.COMPLETE:
        return "success" if error <= RADIUS_M else "outside_radius"
    if now >= timeout:
        return "mission_timeout"
    return {
        Phase.ACQUIRE: "acquisition_timeout",
        Phase.RECOVER: "recovery_timeout",
    }.get(previous, "other_abort")


def run_case(case, config=Config()):
    # Distinct random stream from case selection. Replaying a single seed
    # does not require executing any of the preceding cases.
    rng = Random(f"ticks:{case.seed}")
    camera, mission = Camera(), Mission(config)
    n, e, height = case.start_n_m, case.start_e_m, 0.0
    elapsed_ms = guided = dropped = invalid = violations = 0
    while True:
        now = elapsed_ms / 1000
        previous = mission.phase
        obs = None
        if previous in GUIDED:
            guided += 1
            if rng.random() < case.drop_probability:
                dropped += 1
            else:
                raw = detect(render(camera, n, e, height), now, camera)
                obs = perturb(raw, case.noise_m, rng)
        rejected = previous in GUIDED and not mission.valid(obs, now)
        cmd = mission.step(now, height, obs, landed=height == 0)
        invalid += int(rejected)
        violations += int(rejected and cmd.down > 0)
        if cmd.phase in (Phase.COMPLETE, Phase.ABORT):
            break
        dt_ms = PERIOD_MS + rng.randint(-case.jitter_ms, case.jitter_ms)
        n, e, height = advance(n, e, height, cmd, dt_ms / 1000)
        elapsed_ms += dt_ms

    error = hypot(n, e)
    return dict(
        **asdict(case),
        outcome=cmd.phase.value,
        category=classify(cmd.phase, previous, now, config.mission_s, error),
        duration_s=now,
        touchdown_error_m=round(error, 6) if cmd.phase == Phase.COMPLETE else None,
        guided_ticks=guided,
        dropped_frames=dropped,
        invalid_ticks=invalid,
        invalid_descent_ticks=violations,
    )


def wilson(k, n):
    """Two-sided 95% score interval for a case proportion."""
    z = 1.959963984540054
    center = k + z * z / 2
    margin = z * sqrt(k * (n - k) / n + z * z / 4)
    return [
        round(max(0.0, (center - margin) / (n + z * z)), 6),
        round(min(1.0, (center + margin) / (n + z * z)), 6),
    ]


def summarize(rows):
    count = len(rows)
    categories = Counter(r["category"] for r in rows)
    successes = categories.pop("success", 0)
    aborts = sum(r["outcome"] == Phase.ABORT.value for r in rows)
    return dict(
        cases=count,
        successes=successes,
        aborts=aborts,
        failure_categories=dict(sorted(categories.items())),
        success_fraction_ci95=wilson(successes, count),
        abort_fraction_ci95=wilson(aborts, count),
        **{
            key: sum(r[key] for r in rows)
            for key in ("guided_ticks", "dropped_frames", "invalid_ticks", "invalid_descent_ticks")
        },
    )


def campaign(output, seed, count):
    if count < 1:
        raise ValueError("count must be positive")
    output.mkdir(parents=True, exist_ok=False)
    config = Config()
    rows = [run_case(Variation.sample(seed + i), config) for i in range(count)]
    with (output / "cases.csv").open("x", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=rows[0], lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)
    report = dict(
        model="offline image loop with synthetic post-detection noise",
        first_seed=seed,
        period_ms=PERIOD_MS,
        radius_m=RADIUS_M,
        controller=asdict(config),
        camera=asdict(Camera()),
        opencv=cv2.__version__,
        numpy=np.__version__,
        **summarize(rows),
    )
    (output / "summary.json").write_text(json.dumps(report, indent=2) + "\n")
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True, help="New directory")
    parser.add_argument("--seed", type=int, default=20261228, help="First case seed")
    parser.add_argument("--count", type=int, default=100)
    args = parser.parse_args()
    cv2.setNumThreads(1)
    report = campaign(args.output, args.seed, args.count)
    print(json.dumps(report, indent=2))
    return int(report["invalid_descent_ticks"] > 0)


if __name__ == "__main__":
    raise SystemExit(main())
