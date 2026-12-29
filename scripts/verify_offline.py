"""Reproduce the main offline CI job in an isolated results directory."""

from datetime import datetime, timezone
import os
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]


def main():
    output = (
        ROOT
        / "results"
        / datetime.now(timezone.utc).strftime("verify-%Y%m%dT%H%M%S.%fZ")
    )
    output.mkdir(parents=True)
    env = dict(
        os.environ, PYTHONPATH=str(ROOT / "ros2_ws/src/padlock"), MPLBACKEND="Agg"
    )

    def run(*args):
        print("+ python", *args, flush=True)
        subprocess.run([sys.executable, *args], cwd=ROOT, env=env, check=True)

    run("scripts/check_links.py")
    run("-m", "ruff", "check", "ros2_ws/src/padlock", "scripts", "simulation")
    run("-m", "pytest", "-q", "-m", "not sitl")
    run("-m", "padlock.offline", "--output", output / "regression")
    run("-m", "padlock.benchmark", "--output", output / "comparison")
    run(
        "-m", "padlock.timing", "--offline", "nominal_01", "--output", output / "timing"
    )
    run(
        "-m",
        "padlock.timing",
        "--attempt",
        "results/phase2/sitl/attempts/51843125751/nominal_01",
        "--output",
        output / "archive-timing",
    )
    run("-m", "padlock.robustness", "--output", output / "robustness")
    for name in ("cases.csv", "summary.json"):
        saved = ROOT / "results/phase2/offline/robustness" / name
        current = output / "robustness" / name
        # Ignore only platform-specific newline conversion.
        if saved.read_text(encoding="utf-8") != current.read_text(encoding="utf-8"):
            raise SystemExit(f"Seeded replay differs from {saved}. Inspect {current}.")
    print(f"Offline checks and both seeded references passed. Results in {output}")


if __name__ == "__main__":
    main()
