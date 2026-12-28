#!/usr/bin/env bash
# Run from a shell with ROS Jazzy sourced, after PX4 has been cloned.
set -eo pipefail

fail() { printf "Build prerequisite failed: %s\n" "$*" >&2; exit 1; }
check_revision() {
    local label="$1" dir="$2" expected="$3" actual top
    top="$(git -C "$dir" rev-parse --show-toplevel 2>/dev/null)" || fail "$label checkout missing: $dir"
    [[ "$(realpath "$dir")" == "$top" ]] || fail "$label is not an independent checkout: $dir"
    actual="$(git -C "$dir" rev-parse HEAD)" || fail "Cannot read $label revision"
    [[ "$actual" == "$expected" ]] || fail "$label: expected $expected, found $actual in $dir (left untouched)"
    printf "%s: %s (%s)\n" "$label" "$actual" "$dir"
}
root="$(cd "$(dirname "$0")/.." && pwd)"
px4="${PX4_DIR:-$HOME/PX4-Autopilot}"
px4_ref=6ea3539157ca358c70a515878b77077af7d4611d
msgs_ref=392e831c1f659429ca83902e66820d7094591410

if [[ "${ROS_DISTRO:-}" != jazzy ]]; then
    echo "Source /opt/ros/jazzy/setup.bash before building." >&2
    exit 1
fi
if [[ -n "${VIRTUAL_ENV:-}" ]]; then
    fail "Deactivate the offline virtual environment before building ROS."
fi
for command in git ros2 colcon cmp realpath; do
    command -v "$command" >/dev/null || fail "Missing command: $command"
done
check_revision PX4 "$px4" "$px4_ref"
check_revision "Gazebo models" "$px4/Tools/simulation/gz" e05f4312d3f28aa621157610584a4870406cb6d3
cd "$root/ros2_ws"
if [[ ! -e src/px4_msgs ]]; then
    git clone --no-checkout https://github.com/PX4/px4_msgs.git src/px4_msgs
    git -C src/px4_msgs checkout --detach "$msgs_ref"
fi
check_revision px4_msgs src/px4_msgs "$msgs_ref"
for msg in VehicleLocalPosition VehicleStatus VehicleLandDetected VehicleCommand VehicleAttitude VehicleCommandAck TrajectorySetpoint; do
    cmp "$px4/msg/versioned/$msg.msg" "src/px4_msgs/msg/$msg.msg" || fail "Message definition differs: $msg"
done
cmp "$px4/msg/OffboardControlMode.msg" src/px4_msgs/msg/OffboardControlMode.msg || fail "Message definition differs: OffboardControlMode"
printf "All eight PX4 message definitions matched.\n"
ros2 pkg prefix ros_gz_bridge || fail "Install ros-jazzy-ros-gz-bridge and source Jazzy."
colcon build --symlink-install --packages-up-to padlock
