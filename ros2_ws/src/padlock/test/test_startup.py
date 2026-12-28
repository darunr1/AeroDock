import json
import os
import subprocess
import sys

import pytest

from padlock.startup import (
    GATE,
    GATE_FIELDS,
    cpu_groups,
    process_command,
    release,
    released,
)


def test_startup_release_requires_all_independent_checks(tmp_path):
    checks = dict.fromkeys(GATE_FIELDS, True)
    assert not released(tmp_path, "trial1")
    for field in GATE_FIELDS:
        with pytest.raises(RuntimeError):
            release(tmp_path, "trial1", **(checks | {field: False}))
        assert not released(tmp_path, "trial1")
    release(tmp_path, "trial1", **checks)
    assert released(tmp_path, "trial1")
    assert not released(tmp_path, "trial2")
    with pytest.raises(RuntimeError):
        release(tmp_path, "trial1", **checks)


@pytest.mark.parametrize("data", ["{", "null", "[]", "{}", '{"namespace":"trial1"}'])
def test_malformed_or_partial_release_fails_closed(tmp_path, data):
    (tmp_path / GATE).write_text(data)
    assert not released(tmp_path, "trial1")


def test_cpu_placement_respects_allowed_noncontiguous_cores():
    groups = cpu_groups([7, 3, 5, 11], True)
    assert groups == {"control": [7, 11], "simulation": [3, 5, 7]}
    assert process_command("mission", ["foo"], groups) == [
        "taskset",
        "-c",
        "7,11",
        "foo",
    ]
    assert process_command("clock", ["foo"], groups) == ["taskset", "-c", "7,11", "foo"]
    assert process_command("px4", ["foo"], groups) == ["taskset", "-c", "3,5,7", "foo"]
    assert cpu_groups([3, 5, 7], True) == {}
    assert cpu_groups([3, 5, 7, 11], False) == {}
    assert process_command("mission", ["foo"], {}) == ["foo"]


@pytest.mark.skipif(sys.platform != "linux", reason="Linux taskset")
def test_taskset_child_uses_exact_affinity():
    allowed = os.sched_getaffinity(0)
    groups = cpu_groups(allowed, True)
    if not groups:
        pytest.skip("Fewer than four available CPUs")
    command = [
        sys.executable,
        "-c",
        "import os,json; print(json.dumps(sorted(os.sched_getaffinity(0))))",
    ]
    for name, group in (("mission", "control"), ("px4", "simulation")):
        assert (
            json.loads(subprocess.check_output(process_command(name, command, groups)))
            == groups[group]
        )


def test_software_pacing_preserves_wall_status_freshness_margin():
    from padlock.startup import SOFTWARE_REAL_TIME_FACTOR, validate_software_pacing

    validate_software_pacing(SOFTWARE_REAL_TIME_FACTOR)
    for rtf in (0.50, 0.55, 0.0, -1.0, float("nan")):
        with pytest.raises(ValueError):
            validate_software_pacing(rtf)


def test_control_readers_can_run_concurrently_without_pinning_simulation_to_two_cpus():
    groups = cpu_groups(range(4), True)
    for name in ("mission", "streams", "agent", "clock"):
        assert process_command(name, ["run"], groups)[2] == "2,3"
    assert process_command("camera", ["run"], groups)[2] == "0,1,2"
    assert set(groups["control"]) - set(groups["simulation"]) == {3}
