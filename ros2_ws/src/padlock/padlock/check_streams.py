"""Read-only SITL smoke test. Never publishes vehicle commands."""

import argparse
from math import isfinite
import os
from time import monotonic

import rclpy
from px4_msgs.msg import VehicleLocalPosition, VehicleStatus
from rclpy.qos import QoSProfile, ReliabilityPolicy, qos_profile_sensor_data
from rclpy.utilities import remove_ros_args
from sensor_msgs.msg import CameraInfo, Image

from .image_qos import IMAGE_QOS
from .streams import StreamCheck, missing_camera_only, valid_image, valid_position


def stamp_ns(msg):
    return msg.header.stamp.sec * 1_000_000_000 + msg.header.stamp.nanosec


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--expect-missing-camera",
        action="store_true",
        help="Negative diagnostic only; never use this mode to approve arming.",
    )
    args = parser.parse_args(remove_ros_args()[1:])
    rclpy.init()
    node = rclpy.create_node("padlock_check_streams")
    check = StreamCheck()
    dimensions = {}
    armed_seen = False

    def status(msg):
        nonlocal armed_seen
        armed_seen |= msg.arming_state == msg.ARMING_STATE_ARMED
        check.observe("status", msg.timestamp, not msg.failsafe, monotonic())

    def position(msg):
        check.observe("position", msg.timestamp, valid_position(msg), monotonic())

    def image(msg):
        dimensions["image"] = (msg.width, msg.height)
        check.observe("image", stamp_ns(msg), valid_image(msg), monotonic())

    def info(msg):
        dimensions["intrinsics"] = (msg.width, msg.height)
        valid = all(isfinite(f) and f > 0 for f in (msg.k[0], msg.k[4]))
        check.observe("intrinsics", stamp_ns(msg), valid, monotonic())

    prefix = os.getenv("PX4_UXRCE_DDS_NS", "").strip("/")
    base = ("/" + prefix if prefix else "") + "/fmu/out/"
    latest = QoSProfile(depth=1, reliability=ReliabilityPolicy.BEST_EFFORT)
    for message, topic, callback in (
        (VehicleStatus, base + "vehicle_status_v1", status),
        (VehicleLocalPosition, base + "vehicle_local_position", position),
        (Image, "/padlock/image", image),
        (CameraInfo, "/padlock/camera_info", info),
    ):
        # Preserve the deeper subscription queue for the negative diagnostic,
        # which records whether any camera or armed status was ever received.
        qos = IMAGE_QOS if message is Image else latest
        if args.expect_missing_camera:
            qos = qos_profile_sensor_data
        node.create_subscription(message, topic, callback, qos)
    try:
        deadline = monotonic() + 60.0
        while rclpy.ok() and monotonic() < deadline:
            rclpy.spin_once(node, timeout_sec=0.2)
            if (
                not args.expect_missing_camera
                and not check.missing(monotonic())
                and dimensions["image"] == dimensions["intrinsics"]
            ):
                node.get_logger().info(
                    f"PX4 and camera streams ready {dimensions['image']}; "
                    f"freshness {check.diagnostics(monotonic())}"
                )
                return 0
        missing = check.missing(monotonic())
        if args.expect_missing_camera:
            passed = rclpy.ok() and missing_camera_only(missing, dimensions, armed_seen)
            node.get_logger().info(
                f"Missing camera diagnostic: passed={passed}, missing={missing}, "
                f"sizes={dimensions}, armed_seen={armed_seen}; "
                f"freshness {check.diagnostics(monotonic())}"
            )
            return int(not passed)
        node.get_logger().error(
            f"Missing, stale or invalid streams {missing}, sizes {dimensions}; "
            f"freshness {check.diagnostics(monotonic())}"
        )
        return 1
    finally:
        node.destroy_node()
        rclpy.try_shutdown()
