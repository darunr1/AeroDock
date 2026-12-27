from types import SimpleNamespace

from padlock.streams import (
    StreamCheck,
    missing_camera_only,
    valid_image,
    valid_position,
)


def test_all_streams_must_advance_and_remain_fresh():
    check = StreamCheck()
    for key in check.count:
        for i in range(1, 4):
            check.observe(key, i, True, i / 10)
    assert check.missing(0.4) == []
    check.observe("image", 3, True, 0.5)
    check.observe("position", 4, False, 0.5)
    assert check.missing(0.5) == ["position"]
    assert len(check.missing(2)) == 4


def test_reject_truncated_image_and_invalid_estimate():
    image = SimpleNamespace(width=4, height=2, step=12, encoding="rgb8", data=bytes(24))
    assert valid_image(image)
    image.data = bytes(22)
    assert not valid_image(image)
    position = SimpleNamespace(xy_valid=True, z_valid=True, x=0, y=0, z=-1)
    assert valid_position(position)
    position.z = float("nan")
    assert not valid_position(position)


def test_missing_bridge_requires_healthy_px4_no_camera_and_no_arming():
    assert missing_camera_only(["image", "intrinsics"], {}, False)
    assert not missing_camera_only(["status", "image", "intrinsics"], {}, False)
    assert not missing_camera_only(
        ["image", "intrinsics"], {"image": (640, 480)}, False
    )
    assert not missing_camera_only(["image", "intrinsics"], {}, True)
    assert not missing_camera_only([], {}, False)


def test_duplicates_cannot_count_or_refresh_and_regression_cannot_lower_stamp():
    c = StreamCheck()
    for i in range(1, 4):
        c.observe("position", i, True, i / 10)
    assert "position" not in c.missing(0.4)
    for i in range(5, 15):
        c.observe("position", 3, True, i / 10)
    assert "position" in c.missing(1.4)
    c.observe("position", 2, True, 1.5)
    c.observe("position", 3, True, 1.6)
    assert c.count["position"] == 0
    for i in range(4, 7):
        c.observe("position", i, True, 1.6 + i / 10)
    assert "position" not in c.missing(2.3)
    c.observe("position", 6, False, 2.4)
    assert "position" in c.missing(2.4)


def test_px4_two_hz_status_wall_deadline_is_not_relaxed_for_slow_simulation():
    from padlock.startup import PX4_STATUS_SIM_PERIOD_S, SOFTWARE_REAL_TIME_FACTOR

    slow = StreamCheck()
    healthy = StreamCheck()
    slow_interval = PX4_STATUS_SIM_PERIOD_S / 0.5 + 0.01
    healthy_interval = PX4_STATUS_SIM_PERIOD_S / SOFTWARE_REAL_TIME_FACTOR + 0.01
    for n in range(1, 4):
        slow.observe("status", n, True, n * slow_interval)
        healthy.observe("status", n, True, n * healthy_interval)
    assert "status" in slow.missing(3 * slow_interval)
    assert "status" not in healthy.missing(3 * healthy_interval)
    assert slow.diagnostics(3 * slow_interval)["status"]["consecutive"] == 1
    assert slow.diagnostics(3 * slow_interval)["status"]["last_interval_s"] > 1
