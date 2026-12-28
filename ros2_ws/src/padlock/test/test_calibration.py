"""Selected Gazebo images. Run pytest -s on this file to see pose residuals."""

import ast
import csv
from math import hypot, sqrt
from pathlib import Path

import cv2
import numpy as np
import pytest

from padlock import perception
from padlock.perception import Intrinsics, estimate

EVIDENCE = Path(__file__).resolve().parents[4] / "results/phase2/calibration"
EAST_FACING = [sqrt(0.5), 0, 0, sqrt(0.5)]
LEVEL = [1, 0, 0, 0]
# Independent fixture geometry from simulation/calibrate.py. Never treat
# historical detector outputs (including failed decodes) as ground truth.
POSES = [(0.0, 0.0, 2.0), (0.35, -0.50, 3.0), (-0.40, 0.25, 2.5)]
STATIC = [
    # Capture run, width, height, expected ID (None means no marker).
    ("51836677998", 1280, 960, None),
    ("51841558473", 1280, 960, 0),
    ("51843723339", 640, 480, 0),
    ("51844728820", 640, 480, 0),
]


def load_frame(run, name, index, width, height):
    directory = EVIDENCE / run
    path = directory / name
    frame = cv2.imread(str(path), cv2.IMREAD_GRAYSCALE)
    assert frame is not None, f"{path}: missing or unreadable frame"
    if name == "airborne.jpg":
        assert frame.shape == (560, 640), f"{path}: unexpected recording format"
        frame = frame[:480]  # remove only the status strip
    assert frame.shape == (height, width), f"{path}: unexpected sensor dimensions"
    with (directory / "calibration.csv").open() as f:
        rows = [r for r in csv.DictReader(f) if int(r["pose"]) == index]
    assert rows, f"{path}: missing calibration for fixture {index}"
    k = ast.literal_eval(rows[0]["K"])
    return frame, Intrinsics(width, height, k), rows


@pytest.mark.parametrize("run,width,height,expected_id", STATIC)
@pytest.mark.parametrize("index", range(3), ids=lambda i: f"fixture{i}.png")
def test_stationary_replay(run, width, height, expected_id, index):
    name = f"fixture{index}.png"
    label = f"{run}/{name} OpenCV {cv2.__version__}"
    frame, camera, rows = load_frame(run, name, index, width, height)
    pose = tuple(float(rows[0][f"expected_{axis}"]) for axis in "ned")
    assert pose == POSES[index], f"{label}: fixture geometry changed"
    obs = estimate(frame, camera, 1.0, EAST_FACING, mount_up_m=0)
    if expected_id is None:
        assert len(rows) == 10 and all(r["passed"] == "False" for r in rows)
        assert obs is None, f"{label}: false detection {obs}"
        print(f"{label} empty rejected")
        return
    assert obs is not None, f"{label}: missing ID {expected_id}"
    assert obs.tag_id == expected_id, f"{label}: unexpected ID {obs.tag_id}"
    n, e, d = pose
    xy = hypot(obs.north - n, obs.east - e)
    depth = abs(obs.depth - d)
    print(f"{label} id={obs.tag_id} xy_m={xy:.8f} depth_m={depth:.8f}")
    assert xy <= 0.05, f"{label}: horizontal residual {xy:.6f} m exceeds 0.05 m"
    assert depth <= 0.15, f"{label}: depth residual {depth:.6f} m exceeds 0.15 m"


@pytest.fixture
def airborne():
    # Frame 287 from descent_long. Only the camera profile is shared
    # with the static rig. There is no synchronized reference pose.
    frame, camera, _ = load_frame("51843723339", "airborne.jpg", 0, 640, 480)
    return frame, camera


def test_airborne_replay(airborne):
    frame, camera = airborne
    obs = estimate(frame, camera, 1.0, LEVEL)
    label = f"51843723339/airborne.jpg OpenCV {cv2.__version__}"
    assert obs and obs.tag_id == 0, f"{label}: expected ID 0, got {obs}"
    assert 2 < obs.depth < 3, f"{label}: implausible scale {obs.depth} m"
    print(f"{label} id=0 depth_m={obs.depth:.8f}")


def test_airborne_retry_uses_original_intrinsics(airborne, monkeypatch):
    frame, camera = airborne
    find = perception._find
    calls = []

    def miss_native(gray):
        calls.append(gray.shape)
        if len(calls) == 1:
            # Some versions decode natively. Exercise the retry regardless.
            return [], None, []
        expected = cv2.resize(frame, None, fx=2, fy=2, interpolation=cv2.INTER_LINEAR)
        assert np.array_equal(gray, expected), "airborne.jpg: non-bilinear retry"
        return find(gray)

    monkeypatch.setattr(perception, "_find", miss_native)
    obs = estimate(frame, camera, 1.0, LEVEL)
    assert calls == [(480, 640), (960, 1280)], "airborne.jpg: expected one 2x retry"
    assert obs and obs.tag_id == 0 and 2 < obs.depth < 3, (
        f"airborne.jpg: retry lost target or changed source scale: {obs}"
    )


@pytest.mark.parametrize("ids", [[1], [0, 1], [0, 0]])
@pytest.mark.parametrize("retry", [False, True], ids=["native", "enlarged"])
def test_airborne_rejects_wrong_or_ambiguous_ids(airborne, monkeypatch, ids, retry):
    frame, camera = airborne
    calls = []

    def decode(gray):
        calls.append(gray.shape)
        if retry and len(calls) == 1:
            return [], None, []
        return [], np.array(ids, dtype=np.int32).reshape(-1, 1), []

    monkeypatch.setattr(perception, "_find", decode)
    assert estimate(frame, camera, 1.0, LEVEL) is None
    assert len(calls) == (2 if retry else 1), "airborne.jpg: retried a decoded ID"


def test_retry_cannot_rescue_undersized_source_quad(airborne, monkeypatch):
    frame, camera = airborne
    # A 20 px square on the enlarged image spans only 10 source pixels.
    quad = np.float32([[[630, 470], [650, 470], [650, 490], [630, 490]]])
    answers = iter([([], None, []), ([quad], np.int32([[0]]), [])])
    monkeypatch.setattr(perception, "_find", lambda gray: next(answers))

    def unexpected_pose(*args, **kwargs):
        pytest.fail("airborne.jpg: undersized source quad reached pose estimation")

    monkeypatch.setattr(cv2, "solvePnP", unexpected_pose)
    assert estimate(frame, camera, 1.0, LEVEL) is None


@pytest.mark.parametrize("width,expected_calls", [(640, 2), (1280, 1)])
def test_undecoded_retry_budget(width, expected_calls, monkeypatch):
    run = "51836677998" if width == 1280 else "51843723339"
    frame, cam, _ = load_frame(run, "fixture0.png", 0, width, width * 3 // 4)
    calls = []

    def miss(gray):
        calls.append(gray.shape)
        return [], None, []

    monkeypatch.setattr(perception, "_find", miss)
    assert estimate(frame, cam, 1.0, EAST_FACING, 0) is None
    assert len(calls) == expected_calls, f"{run}/fixture0.png: wrong retry count"
