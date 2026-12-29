"""Verify the filmed diagnostics against their own archived evidence."""

import json
from pathlib import Path
from zipfile import ZipFile

import cv2
import numpy as np
import pytest

from padlock.benchmark import flight_events, join_truth, score, verify_landing
from padlock.evidence import CLIPS, table
from padlock.offline import SCENARIOS

ROOT = Path(__file__).resolve().parents[4]
SITL = ROOT / "results/phase2/sitl"


@pytest.mark.parametrize(
    "run,confirmed,disarmed,cm",
    [
        ("51843723339", 29.952, 31.980, 1.54),
        ("51845597550", 30.160, 32.136, 1.43),
    ],
)
def test_log_cards_and_frame_index(run, confirmed, disarmed, cm):
    prefix, revision, _ = CLIPS[run]
    with ZipFile(SITL / "attempts" / f"{run}.zip") as z:
        meta = json.loads(z.read(f"{prefix}/attempt.json"))
        assert meta["revision"] == revision
        case = next(c for c in SCENARIOS if c.name == meta["case"]["name"])
        ticks = table(z.read(f"{prefix}/ticks.csv"))
        frames = table(z.read(f"{prefix}/frames.csv"))
        truth = table(z.read(f"{prefix}/truth.csv"))
        outcome = json.loads(z.read(f"{prefix}/outcome.json"))
        assessment = json.loads(z.read(f"{prefix}/assessment.json"))
    phases = {r["sim_s"]: r["phase"] for r in ticks}
    assert frames and all(phases[f["tick_sim_s"]] == f["phase"] for f in frames)
    join_truth(ticks, truth, case)
    verify_landing(ticks)
    result = score(case, ticks, outcome, "feedback", sitl=True)
    assert result == assessment and result["outcome"] == "COMPLETE"
    assert round(result["touchdown_error_m"] * 100, 2) == cm
    events = flight_events(ticks)
    assert events["confirmed_s"] == pytest.approx(confirmed)
    assert events["disarmed_s"] == pytest.approx(disarmed)
    if case.name == "descent_long":
        masked = [r for r in ticks if r["dropout"] == "1"]
        assert len(masked) == 29 and all(
            r["phase"] == "RECOVER" and float(r["cmd_d_mps"]) == 0 for r in masked
        )
        assert float(masked[0]["time_s"]) == pytest.approx(18.044)
        resumed = next(
            r for r in ticks if float(r["time_s"]) > 18.044 and r["valid"] == "1"
        )
        assert float(resumed["time_s"]) == pytest.approx(19.552)
        assert resumed["phase"] == "ALIGN"


def test_demo_and_preview_contain_the_recorded_interruption():
    media = ROOT / "docs/media"
    video = cv2.VideoCapture(str(media / "aerodock-demo.mp4"))
    try:
        assert video.isOpened()
        assert video.get(cv2.CAP_PROP_FRAME_COUNT) == 1725
        assert video.get(cv2.CAP_PROP_FPS) == pytest.approx(25)
        video.set(cv2.CAP_PROP_POS_FRAMES, 46 * 25)
        ok, frame = video.read()
        assert ok and frame.shape == (720, 1280, 3)
    finally:
        video.release()
    preview = cv2.imread(str(media / "demo-preview.png"))
    assert np.mean(cv2.absdiff(frame, preview)) < 2
    # Camera pixels from the held source frame, allowing for H.264 re-encoding.
    source = cv2.VideoCapture(str(SITL / "descent_long.mp4"))
    differences = []
    try:
        while True:
            ok, original = source.read()
            if not ok:
                break
            pts = source.get(cv2.CAP_PROP_POS_MSEC)
            if 18450 <= pts <= 18750:
                differences.append(
                    np.mean(
                        cv2.absdiff(frame[116:596, 152:792], original[60:540, 24:664])
                    )
                )
    finally:
        source.release()
    assert differences and min(differences) < 2
