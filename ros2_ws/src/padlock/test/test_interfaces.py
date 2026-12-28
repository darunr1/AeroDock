"""Run with the built ROS overlay. No DDS traffic or flight commands."""

import math
import pytest

pytestmark = pytest.mark.sitl


def test_equal_status_timestamp_cannot_extend_health_or_hide_failsafe():
    pytest.importorskip("rclpy")
    from padlock.sitl import Adapter
    from px4_msgs.msg import VehicleStatus

    adapter = Adapter.__new__(Adapter)
    key = "vehicle_status_v1"
    adapter.data = {key: (1000, VehicleStatus(), 1.25)}
    adapter.bad, adapter.duplicates = set(), set()
    adapter.save(key, VehicleStatus(failsafe=True), 1000)
    assert adapter.data[key][1].failsafe and adapter.data[key][2] == 1.25
    assert not adapter.bad
    adapter.save(key, VehicleStatus(), 999)
    adapter.save(key, VehicleStatus(), 1000)
    assert key in adapter.bad and adapter.data[key][2] == 1.25
    adapter.save(key, VehicleStatus(), 1001)
    assert not adapter.bad and adapter.data[key][0] == 1001


def test_generated_messages_and_guard(monkeypatch):
    pytest.importorskip("rclpy")
    from padlock.sitl import request, setpoint, namespace
    from padlock.mission import Command, Phase
    from px4_msgs.msg import VehicleStatus
    from rclpy.serialization import serialize_message, deserialize_message

    assert VehicleStatus.MESSAGE_VERSION == 1
    msg = setpoint(Command(Phase.DESCEND, 0.1, 0.2, 0.3), 1234)
    out = deserialize_message(serialize_message(msg), type(msg))
    assert list(out.velocity) == pytest.approx([0.1, 0.2, 0.3])
    assert all(math.isnan(x) for x in (*out.position, *out.acceleration, out.yaw))
    assert [request(k, 1).command for k in ("arm", "land", "mode")] == [400, 21, 176]
    monkeypatch.delenv("PADLOCK_PX4_PID", raising=False)
    with pytest.raises(RuntimeError):
        namespace()


def test_launch_camera_defaults():
    pytest.importorskip("rclpy")
    from launch import LaunchContext
    from launch.launch_description_sources import PythonLaunchDescriptionSource
    from ament_index_python.packages import get_package_share_directory
    from pathlib import Path

    path = Path(get_package_share_directory("padlock")) / "launch" / "camera.launch.py"
    desc = PythonLaunchDescriptionSource(str(path)).get_launch_description(
        LaunchContext()
    )
    assert {a.name for a in desc.get_launch_arguments()} == {
        "image_topic",
        "info_topic",
    }


def test_latest_stream_and_camera_duplicate_regression():
    pytest.importorskip("rclpy")
    from padlock.sitl import Adapter, LATEST_SAMPLE_QOS
    from sensor_msgs.msg import Image, CameraInfo

    assert LATEST_SAMPLE_QOS.depth == 1
    adapter = Adapter.__new__(Adapter)
    adapter.frames, adapter.cached, adapter.last_image = [], (None, None), 0
    adapter.data, adapter.bad = {}, set()
    image = Image(width=4, height=4, encoding="mono8", step=4, data=bytes(16))
    image.header.stamp.sec = 10
    info = CameraInfo(
        width=4, height=4, k=[2.0, 0.0, 2.0, 0.0, 2.0, 2.0, 0.0, 0.0, 1.0]
    )
    adapter.data["info"] = (10_000_000_000, info, 20.0)
    adapter.image(image)
    adapter.image(image)
    assert adapter.frames == [image]
    assert adapter.camera_sample(10.1, 20.1) == (image, info, 10.0)
    assert adapter.camera_sample(10.3, 20.1) is None
    assert adapter.camera_sample(10.1, 21.1) is None
    earlier = Image()
    earlier.header.stamp.sec = 9
    adapter.image(earlier)
    adapter.image(image)
    assert not adapter.frames
    later = Image(width=4, height=4, encoding="mono8", step=4, data=bytes(16))
    later.header.stamp.sec, later.header.stamp.nanosec = 10, 50_000_000
    adapter.image(later)
    assert adapter.camera_sample(10.1, 20.1) is not None

    later.data = bytes(15)
    assert adapter.camera_sample(10.1, 20.1) is None
    later.data = bytes(16)
    info.k[0] = 0.0
    assert adapter.camera_sample(10.1, 20.1) is None


def test_controller_never_publishes_before_independent_launch_release(
    monkeypatch, tmp_path
):
    pytest.importorskip("rclpy")
    import io as stdio
    from types import SimpleNamespace
    from padlock import sitl
    from padlock.flight import Flight, State
    from padlock.mission import Mission
    from padlock.offline import SCENARIOS

    monkeypatch.setenv("PX4_UXRCE_DDS_NS", "padlock_123")
    clock = [0.0]
    sent = []
    adapter = SimpleNamespace(
        node=None,
        sim=0.0,
        clock_wall=0.0,
        broken=False,
        data={},
        bad=set(),
        frames=[],
        state=lambda wall: State(
            True,
            True,
            False,
            False,
            False,
            True,
            1,
            0.0,
            0,
            settled=True,
            camera_ready=True,
        ),
        send=sent.append,
    )
    publisher = SimpleNamespace(get_subscription_count=lambda: 1)
    adapter.mode = adapter.sp = adapter.cmd = publisher

    def spin(*args, **kwargs):
        clock[0] += 1
        adapter.sim = clock[0] / 20
        adapter.clock_wall = clock[0]

    monkeypatch.setattr(sitl, "monotonic", lambda: clock[0])
    monkeypatch.setattr(sitl.rclpy, "ok", lambda: True)
    monkeypatch.setattr(sitl.rclpy, "spin_once", spin)
    flight = Flight(Mission())
    file = stdio.StringIO()
    sitl.run(adapter, SCENARIOS[0], flight, file, "missing", tmp_path)
    assert flight.reason == "startup timeout"
    assert not sent and not file.getvalue()


def test_bridge_image_delivery_keeps_latest_complete_frame():
    pytest.importorskip("rclpy")
    from rclpy.qos import ReliabilityPolicy, HistoryPolicy
    from padlock import check_streams, sitl

    assert check_streams.IMAGE_QOS is sitl.IMAGE_QOS
    assert sitl.IMAGE_QOS.reliability == ReliabilityPolicy.RELIABLE
    assert sitl.IMAGE_QOS.history == HistoryPolicy.KEEP_LAST
    assert sitl.IMAGE_QOS.depth == 1
    assert sitl.LATEST_SAMPLE_QOS.reliability == ReliabilityPolicy.BEST_EFFORT
