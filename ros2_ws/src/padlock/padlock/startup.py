"""Simulation startup synchronization and hosted process placement.

Neither launch readiness nor CPU affinity substitutes for PX4/camera health.
"""

import json
from math import isfinite
from pathlib import Path

from .streams import STREAM_FRESHNESS_WALL_S

# Pinned PX4 Commander.cpp publishes vehicle_status at 2 Hz in simulation
# time, or immediately when changed. The smoke gate measures wall time.
PX4_STATUS_SIM_PERIOD_S = 0.5
SOFTWARE_REAL_TIME_FACTOR = 0.60


def validate_software_pacing(rtf):
    """Leave at least 10% of the existing wall freshness budget for jitter."""
    if (
        not isfinite(rtf)
        or rtf <= 0
        or PX4_STATUS_SIM_PERIOD_S / rtf > 0.9 * STREAM_FRESHNESS_WALL_S
    ):
        raise ValueError("Software RTF leaves insufficient PX4 status freshness margin")


GATE = "startup-ready.json"
GATE_FIELDS = ("pad_spawned", "streams_passed", "truth_receiving", "gcs_running")
CONTROL_PROCESSES = frozenset(("mission", "clock", "agent", "streams"))


def release(directory, namespace, **checks):
    """Publish only after every independent prerequisite succeeds, atomically."""
    if set(checks) != set(GATE_FIELDS) or any(
        checks[k] is not True for k in GATE_FIELDS
    ):
        raise RuntimeError("Unmet launch prerequisites; refusing flight release")
    path = Path(directory) / GATE
    if path.exists():
        raise RuntimeError("Unexpected previous launch release")
    pending = path.with_suffix(".pending")
    with pending.open("x") as f:
        json.dump({"namespace": namespace, **checks}, f)
    pending.rename(path)


def released(directory, namespace):
    """Only the correct attempt's completed readiness record permits startup."""
    try:
        data = json.loads((Path(directory) / GATE).read_text())
    except (OSError, ValueError):
        return False
    return (
        isinstance(data, dict)
        and set(data) == {"namespace", *GATE_FIELDS}
        and data["namespace"] == namespace
        and all(data[k] is True for k in GATE_FIELDS)
    )


def cpu_groups(allowed, isolate):
    """Leave one CPU free of simulation work and a second for control bursts."""
    cpus = sorted(set(allowed))
    if not isolate or len(cpus) < 4:
        return {}
    return {"control": cpus[-2:], "simulation": cpus[:-1]}


def process_command(name, args, groups):
    """Use taskset's exec so PID/process-group identity and cleanup stay intact."""
    if not groups:
        return list(args)
    group = "control" if name in CONTROL_PROCESSES else "simulation"
    return ["taskset", "-c", ",".join(map(str, groups[group])), *args]


def host_snapshot():
    """Collect lightweight Linux scheduler/cgroup evidence without modifying it."""
    files = (
        "/proc/stat",
        "/proc/loadavg",
        "/proc/pressure/cpu",
        "/proc/pressure/io",
        "/sys/fs/cgroup/cpu.stat",
        "/sys/fs/cgroup/cpu.pressure",
        "/sys/fs/cgroup/cpu.max",
    )
    snapshot = {}
    for name in files:
        try:
            body = Path(name).read_text()
            snapshot[name] = body.splitlines()[0] if name == "/proc/stat" else body
        except OSError:
            snapshot[name] = None
    return snapshot
