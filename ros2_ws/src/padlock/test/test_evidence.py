"""Viewer integrity checks on both deliberately incomplete and recorded inputs."""

import json
from pathlib import Path
from zipfile import ZipFile

import pytest

from padlock.evidence import load, read_ticks, render, trial

ROOT = Path(__file__).resolve().parents[4]


def test_unknowns_and_invalid_time_are_not_zero_measurements():
    notes = set()
    ticks = read_ticks(
        [
            {"time_s": "0", "guided": "1", "valid": "0", "cmd_d_mps": "0"},
            {"time_s": "nan"},
            {"time_s": "0"},
            {"time_s": "1", "guided": "1", "valid": "", "true_n_m": "inf"},
            {"time_s": "0.5"},
            {"time_s": "1.05", "guided": "0", "valid": "0"},
        ],
        notes,
    )
    assert [t["observation"] for t in ticks] == ["invalid", "unknown", "inactive"]
    assert [t["down"] for t in ticks] == [0, None, None]
    assert ticks[1]["n"] is None and notes
    json.dumps(ticks, allow_nan=False)


def test_missing_files_and_invalid_zip_keep_the_saved_outcome(tmp_path):
    (tmp_path / "offline").mkdir()
    (tmp_path / "offline/ticks.zip").write_bytes(b"truncated")
    (tmp_path / "offline/trials.csv").write_text(
        "controller,scenario,outcome,passed,landing_success\nfeedback,descent_timeout,ABORT,True,False\n"
    )
    data = load(tmp_path)
    assert data["warnings"]
    row = data["campaigns"][-1]["trials"][0]
    assert row["passed"] and row["landing"] is False and row["outcome"] == "ABORT"
    assert row["ticks"] == [] and row["error"] is None and row["notes"]
    assert all(t["video"] is None for c in data["campaigns"] for t in c["trials"])


@pytest.mark.parametrize("meta", ["{", "null", '{"case":{"name":"wrong"}}'])
def test_unidentified_attempt_is_never_paired_with_video(tmp_path, meta):
    with ZipFile(tmp_path / "sample.zip", "w") as archive:
        archive.writestr("trial/attempt.json", meta)
        archive.writestr("trial/ticks.csv", "time_s,phase\n0,ALIGN\n")
        row = trial(
            dict(controller="feedback", scenario="nominal_01"), archive, "trial"
        )
        assert row["notes"] and not row["ticks"] and row["passed"] is None


def test_missing_truth_keeps_timeline_without_estimated_coordinates(tmp_path):
    with ZipFile(tmp_path / "sample.zip", "w") as archive:
        archive.writestr(
            "case/attempt.json",
            json.dumps(dict(case=dict(name="test", start_n=0, start_e=0))),
        )
        archive.writestr(
            "case/ticks.csv",
            "time_s,sim_s,phase,guided,valid,cmd_d_mps\n0,5,ALIGN,1,1,0\n",
        )
        row = trial(
            dict(controller="feedback", scenario="test"),
            archive,
            "case",
            clip=(tmp_path / "missing.mp4", ""),
        )
        assert row["ticks"][0]["phase"] == "ALIGN"
        assert row["ticks"][0]["n"] is None and row["video"] is None and row["notes"]


def test_log_text_cannot_close_the_embedded_json():
    content = {"scenario": "</script><script>alert(1)</script>"}
    raw = render("<!--EVIDENCE-->", content)
    assert "<" not in raw and json.loads(raw) == content


def test_archives_are_distinct_from_the_two_diagnostics():
    data = load(ROOT / "results/phase2")
    assert not data["warnings"]
    groups = {c["label"]: c["trials"] for c in data["campaigns"]}
    assert len(groups["Offline · paired model"]) == 30
    for run in ("51844728820", "51846342841", "51846729789"):
        trials = groups["Scored SITL · " + run]
        assert len(trials) == 30
        assert all(t["ticks"] and t["video"] is None for t in trials)
    (recovery,) = groups["Diagnostic · 51845597550"]
    assert recovery["video"].endswith("/descent_long.mp4")
    masked = [t for t in recovery["ticks"] if t["masked"]]
    assert len(masked) == 29 and all(t["down"] == 0 for t in masked)
    assert masked[0]["t"] == pytest.approx(18.044)
    assert masked[0]["phase"] == "RECOVER"
    assert recovery["ticks"][0]["n"] == pytest.approx(-0.5, abs=0.001)
    assert recovery["ticks"][0]["e"] == pytest.approx(-0.7, abs=0.001)
    assert groups["Diagnostic · 51843723339"][0]["video"].endswith("/nominal_01.mp4")
    assert sum(bool(t["video"]) for rows in groups.values() for t in rows) == 2
    assert all(not t["notes"] for rows in groups.values() for t in rows)
    assert "EVIDENCE-->" not in render(
        (ROOT / "scripts/viewer.html").read_text(encoding="utf-8"), data
    )
