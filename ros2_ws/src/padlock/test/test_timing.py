"""Timing remains optional, per-attempt and independent of mission scoring."""

import json
import os
from pathlib import Path
import subprocess
import sys

import pytest

from padlock import timing
from padlock.offline import SCENARIOS, run_trial

ROOT = Path(__file__).resolve().parents[4]
ARCHIVE = ROOT / "results/phase2/sitl/attempts/51843125751/nominal_01"


def test_percentiles_and_empty_input():
    result = timing.stats([0, 10, "", None, "nan", "inf", -0.1], "wall")
    assert result == dict(
        clock="wall", n=2, missing_or_invalid=5, p50_ms=5, p95_ms=9.5, p99_ms=9.9
    )
    empty = timing.stats([], "sim")
    assert empty["n"] == 0
    assert all(empty[key] is None for key in ("p50_ms", "p95_ms", "p99_ms"))
    assert timing.stats([0], "wall")["p99_ms"] == 0
    assert timing.intervals([1], "wall")["n"] == 0


def test_invalid_pairs_are_counted_without_sorting_or_bridging_gaps():
    stats = timing.intervals([1, 1.05, None, 3, 3, 2, "inf", 4], "sim")
    assert stats["n"] == 1 and stats["missing_or_invalid"] == 6
    assert stats["p95_ms"] == pytest.approx(50)


def test_separate_clocks_and_cached_observations():
    ticks = [
        dict(wall_s=2000.0, sim_s=1.00, stamp_s=1.00, guided=1),
        dict(wall_s=2000.1, sim_s=1.05, stamp_s=1.00, guided=1),
        dict(wall_s=2000.2, sim_s=1.10, stamp_s=1.20, guided=1),  # future
        dict(wall_s=2000.3, sim_s=1.15, stamp_s="", guided=1),
        dict(wall_s=2000.4, sim_s=1.20, stamp_s="", guided=0),
    ]
    profile = dict(
        detection_ms=[2, 4],
        supervisor_ms=[0.2] * 5,
        frame_sim_s=[0.95, 1.05, 1.05],
        frame_wall_s=[811.0, 811.3, 811.6],
    )
    report = timing.summarize(ticks, [], profile)
    metrics = report["metrics"]
    assert metrics["update_wall"]["p50_ms"] == pytest.approx(100)
    assert metrics["update_sim"]["p50_ms"] == pytest.approx(50)
    assert metrics["observation_age"]["p50_ms"] == pytest.approx(25)
    assert metrics["observation_age"]["missing_or_invalid"] == 2
    assert metrics["frame_delivery"]["p50_ms"] == pytest.approx(300)
    assert metrics["frame_source"]["p50_ms"] == pytest.approx(100)
    assert metrics["frame_source"]["missing_or_invalid"] == 1
    assert metrics["detection"]["n"] == 2
    assert metrics["supervisor"]["n"] == 5
    assert report["unavailable"] == ["saved_frame_spacing", "saved_frame_age"]


def test_legacy_attempt_retains_missing_data_and_recorder_subsampling():
    report = timing.analyze(ARCHIVE)
    metrics = report["metrics"]
    assert report["host"] is None and report["probe_floor"] is None
    assert report["ticks"] == 268 and report["guided_ticks"] == 4
    assert metrics["update_sim"]["n"] == metrics["update_wall"]["n"] == 267
    assert metrics["observation_age"]["n"] == 3
    assert metrics["observation_age"]["missing_or_invalid"] == 1
    assert metrics["saved_frame_spacing"]["n"] == 56
    assert metrics["saved_frame_age"]["n"] == 57
    assert report["unavailable"] == [
        "detection",
        "supervisor",
        "frame_delivery",
        "frame_source",
    ]
    json.dumps(report, allow_nan=False)


def test_probe_preserves_exceptions_and_measures_failed_calls(monkeypatch):
    times = iter([5_000_000, 8_000_000])
    monkeypatch.setattr(timing, "perf_counter_ns", lambda: next(times))
    probe = timing.Profile()

    def fail():
        raise ValueError("bad frame")

    with pytest.raises(ValueError, match="bad frame"):
        probe.timed(fail, probe.detection_ms)()
    assert probe.detection_ms == [3.0]


@pytest.mark.parametrize("case", [SCENARIOS[1], SCENARIOS[-1]], ids=lambda c: c.name)
def test_optional_profile_preserves_trajectory_and_outcome(case, tmp_path):
    plain = tmp_path / "plain"
    plain.mkdir()
    result = run_trial(case, plain)
    assert not (plain / "profile.json").exists()
    report = timing.offline(case, tmp_path)
    assert report["outcome"] == result
    source = timing.read_rows(plain / f"{case.name}.csv")
    measured = timing.read_rows(tmp_path / f"{case.name}.csv")
    assert "wall_s" not in source[0] and "stamp_s" not in source[0]
    assert [{k: r[k] for k in source[0]} for r in measured] == source
    valid = sum(int(r["valid"]) for r in measured)
    metrics = report["metrics"]
    assert metrics["observation_age"]["n"] == valid > 0
    assert metrics["observation_age"]["p99_ms"] == 0
    assert metrics["detection"]["n"] == valid
    assert metrics["supervisor"]["n"] == len(source)
    assert metrics["update_sim"]["p99_ms"] == pytest.approx(50)
    assert metrics["frame_delivery"]["n"] == valid - 1
    assert report["host"]["opencv"] and report["probe_floor"]["n"] == 1000
    assert set(report["unavailable"]) == {"saved_frame_spacing", "saved_frame_age"}
    json.dumps(report, allow_nan=False)


@pytest.mark.parametrize("case", ["suite", "calibrate"])
def test_profile_is_only_for_individual_sitl_missions(case):
    result = subprocess.run(
        [sys.executable, str(ROOT / "scripts/sitl.py"), case, "--profile"],
        capture_output=True,
        text=True,
        cwd=ROOT,
        env={**os.environ, "PYTHONPATH": str(ROOT / "ros2_ws/src/padlock")},
    )
    assert result.returncode == 2
    assert "Profile a single mission" in result.stderr


def test_preflight_failure_and_missing_attempt_are_distinct(tmp_path):
    with pytest.raises(FileNotFoundError):
        timing.analyze(tmp_path)
    (tmp_path / "attempt.json").write_text("{}")
    report = timing.analyze(tmp_path)
    assert report["missing_inputs"] == ["ticks.csv", "frames.csv", "profile.json"]
    assert set(report["unavailable"]) == set(report["metrics"])
    assert all(row["p99_ms"] is None for row in report["metrics"].values())


def test_callback_intervals_are_independent_of_recording(tmp_path, monkeypatch):
    probe = timing.Profile()
    with monkeypatch.context() as m:
        times = iter([1_000_000_000, 1_120_000_000, 1_220_000_000])
        m.setattr(timing, "perf_counter_ns", lambda: next(times))
        for stamp in (5.0, 5.05, 5.10):
            probe.frame(stamp)
    probe.save(tmp_path)
    (tmp_path / "ticks.csv").write_text("wall_s,sim_s,guided,stamp_s\n")
    report = timing.analyze(tmp_path)
    assert report["missing_inputs"] == ["frames.csv"]
    assert report["metrics"]["frame_delivery"]["p50_ms"] == pytest.approx(110)
    assert report["metrics"]["frame_source"]["p50_ms"] == pytest.approx(50)
    assert report["metrics"]["saved_frame_spacing"]["n"] == 0
    with pytest.raises(FileExistsError):
        probe.save(tmp_path)
