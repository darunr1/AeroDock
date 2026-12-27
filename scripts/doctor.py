"""Check the selected environment without installing or modifying anything."""

import argparse
import importlib
from importlib import metadata
import os
from pathlib import Path
import platform
import shutil
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
PINS = {
    "PX4": "6ea3539157ca358c70a515878b77077af7d4611d",
    "Gazebo models": "e05f4312d3f28aa621157610584a4870406cb6d3",
    "px4_msgs": "392e831c1f659429ca83902e66820d7094591410",
    "DDS agent": "73622810d984349b80bbac0ef55fc0b694d62222",
}


class Diagnostics:
    def __init__(self):
        self.failures = []

    def check(self, name, valid, detail, fix):
        print(f"[{'OK' if valid else 'FAIL'}] {name}: {detail}")
        if not valid:
            self.failures.append(name)
            print(f"       {fix}")

    def command(self, *args):
        try:
            proc = subprocess.run(args, text=True, capture_output=True, timeout=15)
        except (OSError, subprocess.TimeoutExpired) as exc:
            return False, str(exc)
        return proc.returncode == 0, (proc.stdout or proc.stderr).strip()

    def executable(self, name, fix):
        path = shutil.which(name)
        self.check(name, bool(path), path or "not found", fix)
        return path

    def module(self, name, fix):
        try:
            module = importlib.import_module("cv2" if name == "cv2.aruco" else name)
            if name == "cv2.aruco" and not hasattr(module, "aruco"):
                raise ImportError("OpenCV was built without ArUco support")
            detail = (
                getattr(module, "__version__", None)
                or getattr(module, "__file__", None)
                or "available"
            )
            self.check(name, True, detail, fix)
        except (ImportError, OSError) as exc:
            self.check(name, False, str(exc), fix)

    def revision(self, name, directory, expected):
        # A nested path must be its own checkout, not a subdirectory of ours.
        ok, top = self.command(
            "git", "-C", str(directory), "rev-parse", "--show-toplevel"
        )
        if not ok or Path(top).resolve() != directory.resolve():
            self.check(name, False, f"{directory}: no checkout", "See docs/sitl.md.")
            return
        ok, actual = self.command("git", "-C", str(directory), "rev-parse", "HEAD")
        self.check(
            name,
            ok and actual == expected,
            f"{directory}: {actual}",
            f"Expected {expected}; do not overwrite an existing checkout.",
        )

    def finish(self, mode):
        print(f"{mode} prerequisites: {'FAIL' if self.failures else 'PASS'}")
        if self.failures:
            print("Missing or incompatible:", ", ".join(self.failures))
        print("Prerequisite checks are not a flight, calibration or test result.")
        return int(bool(self.failures))


def offline(d):
    for line in (ROOT / "requirements-dev.txt").read_text().splitlines():
        if not line.strip() or line.startswith("#"):
            continue
        name, expected = line.split("==")
        try:
            actual = metadata.version(name)
        except metadata.PackageNotFoundError:
            actual = "not installed"
        d.check(
            name,
            actual == expected,
            actual,
            f"Install {name}=={expected} using the offline virtual environment.",
        )
    for name in ("numpy", "cv2.aruco", "pytest", "matplotlib"):
        d.module(
            name, "Install requirements-dev.txt in the active virtual environment."
        )


def sitl(d):
    try:
        release = platform.freedesktop_os_release() if sys.platform == "linux" else {}
    except OSError:
        release = {}
    d.check(
        "OS",
        release.get("ID") == "ubuntu" and release.get("VERSION_ID") == "24.04",
        release.get("PRETTY_NAME", platform.platform()),
        "Use Ubuntu 24.04 or a dedicated Ubuntu 24.04 WSL2 instance.",
    )
    d.check(
        "ROS distro",
        os.getenv("ROS_DISTRO") == "jazzy",
        os.getenv("ROS_DISTRO", "unset"),
        "Source /opt/ros/jazzy/setup.bash.",
    )
    d.check(
        "system Python",
        sys.prefix == sys.base_prefix and not os.getenv("VIRTUAL_ENV"),
        sys.executable,
        "Deactivate the offline venv before sourcing ROS.",
    )
    for name in (
        "numpy",
        "cv2.aruco",
        "rclpy",
        "px4_msgs.msg",
        "sensor_msgs.msg",
        "rosgraph_msgs.msg",
        "gz.transport13",
        "gz.msgs10.pose_v_pb2",
    ):
        d.module(
            name, "Install the Ubuntu packages and source the ROS workspace overlay."
        )
    for name in ("ros2", "colcon", "gz", "MicroXRCEAgent", "git", "cmake"):
        d.executable(name, "Install the required package or source the setup scripts.")
    if shutil.which("gz"):
        ok, versions = d.command("gz", "sim", "--versions")
        d.check(
            "Gazebo Harmonic",
            ok and any(v.strip().startswith("8.") for v in versions.splitlines()),
            versions,
            "Source scripts/harmonic.sh after the ROS overlay.",
        )
    if shutil.which("ros2"):
        for pkg in ("ros_gz_bridge", "padlock", "px4_msgs"):
            ok, value = d.command("ros2", "pkg", "prefix", pkg)
            d.check(
                pkg + " prefix",
                ok,
                value,
                "Build and source ros2_ws/install/setup.bash.",
            )
    px4 = Path(os.getenv("PX4_DIR", str(Path.home() / "PX4-Autopilot"))).resolve()
    agent = Path(
        os.getenv("AGENT_DIR", str(Path.home() / "Micro-XRCE-DDS-Agent"))
    ).resolve()
    for name, directory in (
        ("PX4", px4),
        ("Gazebo models", px4 / "Tools/simulation/gz"),
        ("px4_msgs", ROOT / "ros2_ws/src/px4_msgs"),
        ("DDS agent", agent),
    ):
        d.revision(name, directory, PINS[name])
    binary = px4 / "build/px4_sitl_default/bin/px4"
    d.check(
        "PX4 executable", os.access(binary, os.X_OK), binary, "Build px4_sitl_default."
    )
    env = px4 / "build/px4_sitl_default/rootfs/gz_env.sh"
    d.check("Gazebo build environment", env.is_file(), env, "Build px4_gz_plugins.")
    mavproxy = os.getenv("MAVPROXY", str(Path.home() / "padlock-gcs/bin/mavproxy.py"))
    d.executable(mavproxy, "Install the separate MAVProxy venv or set MAVPROXY.")
    print(
        "Rendering: LIBGL_ALWAYS_SOFTWARE="
        + os.getenv("LIBGL_ALWAYS_SOFTWARE", "unset")
    )


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    modes = parser.add_mutually_exclusive_group()
    modes.add_argument(
        "--offline",
        action="store_true",
        help="Check only the pinned Python environment",
    )
    modes.add_argument(
        "--sitl",
        action="store_true",
        help="Check the built simulation environment (default)",
    )
    args = parser.parse_args(argv)
    mode = "offline" if args.offline else "SITL"
    print(
        f"Mode: {mode}\nPlatform: {platform.platform()}\nPython: {sys.version}\nExecutable: {sys.executable}"
    )
    d = Diagnostics()
    d.check(
        "Python",
        sys.version_info[:2] == (3, 12),
        platform.python_version(),
        "Use Python 3.12.",
    )
    if args.offline:
        offline(d)
    else:
        sitl(d)
    return d.finish(mode)


if __name__ == "__main__":
    sys.exit(main())
