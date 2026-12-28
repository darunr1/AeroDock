import csv
from dataclasses import replace
import json
from math import inf, nan
from random import Random

import pytest

from padlock import robustness as stress
from padlock.mission import Config, Observation, Phase


def test_replay_individual_case_and_report(tmp_path):
    first, repeat, single = (tmp_path / name for name in ("a", "b", "one"))
    report = stress.campaign(first, 123, 2)
    stress.campaign(repeat, 123, 2)
    stress.campaign(single, 124, 1)
    for name in ("cases.csv", "summary.json"):
        assert (first / name).read_bytes() == (repeat / name).read_bytes()
    with (first / "cases.csv").open() as f:
        a, b = list(csv.DictReader(f))
    with (single / "cases.csv").open() as f:
        assert b == next(csv.DictReader(f))
    assert a["seed"] != b["seed"] and a["duration_s"] != b["duration_s"]
    assert report == json.loads((first / "summary.json").read_text())
    assert report["successes"] + sum(report["failure_categories"].values()) == 2
    assert report["dropped_frames"] > 0 and report["invalid_descent_ticks"] == 0
    with pytest.raises(FileExistsError):
        stress.campaign(first, 123, 1)
    with pytest.raises(ValueError):
        stress.campaign(tmp_path / "empty", 123, 0)


def test_noise_is_bounded_and_does_not_manufacture_a_pose():
    obs = Observation(3.0, 0, 0.4, -0.3, 1.0)
    rng = Random(38)
    assert stress.perturb(None, 0.02, rng) is None
    assert stress.perturb(obs, 0, rng) == obs
    for _ in range(100):
        noisy = stress.perturb(obs, 0.02, rng)
        assert (noisy.tag_id, noisy.stamp) == (obs.tag_id, obs.stamp)
        for key in ("north", "east", "depth"):
            assert 0 < abs(getattr(noisy, key) - getattr(obs, key)) <= 0.02


@pytest.mark.parametrize("field,value", [
    ("jitter_ms", 50), ("jitter_ms", -1), ("drop_probability", 1.1),
    ("drop_probability", nan), ("noise_m", inf), ("noise_m", -0.01),
])
def test_invalid_variations(field, value):
    with pytest.raises(ValueError):
        replace(stress.Variation.sample(12), **{field: value})


def test_drop_every_frame_and_report_no_touchdown():
    row = stress.run_case(stress.Variation(42, 0, 0, 0, 1, 0))
    assert row["category"] == "acquisition_timeout"
    assert row["outcome"] == "ABORT" and row["touchdown_error_m"] is None
    assert row["guided_ticks"] == row["dropped_frames"] == row["invalid_ticks"] > 0
    assert row["invalid_descent_ticks"] == 0
    assert stress.summarize([row])["aborts"] == 1


@pytest.mark.parametrize("bad", [
    {"tag_id": 1}, {"stamp": -1}, {"stamp": 500}, {"north": nan},
    {"east": inf}, {"depth": -1}, {"depth": 0},
])
def test_invalid_observations_during_descent(monkeypatch, bad):
    def corrupt(image, now, camera):
        obs = Observation(now, 0, 0, 0, 2)
        return replace(obs, **bad) if now >= 7 else obs

    monkeypatch.setattr(stress, "detect", corrupt)
    row = stress.run_case(stress.Variation(0, 0, 0, 0, 0, 0))
    assert row["category"] == "recovery_timeout"
    assert row["duration_s"] == 7 + Config().recover_s
    assert row["invalid_ticks"] > 0 and row["invalid_descent_ticks"] == 0


def test_deadline_radius_and_score_intervals():
    assert stress.classify(Phase.COMPLETE, Phase.LAND, 12, 90, 0.25) == "success"
    assert stress.classify(Phase.COMPLETE, Phase.LAND, 12, 90, 0.251) == "outside_radius"
    assert stress.classify(Phase.ABORT, Phase.RECOVER, 90, 90, 0) == "mission_timeout"
    assert stress.wilson(0, 100) == pytest.approx([0, 0.036993])
    assert stress.wilson(100, 100) == pytest.approx([0.963007, 1])
    assert stress.wilson(50, 100) == pytest.approx([0.403832, 0.596168])
