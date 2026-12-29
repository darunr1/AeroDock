"""Replay all archived SITL slots offline, including every historical miss."""

import math
from pathlib import Path
from zipfile import ZipFile

import pytest

from padlock.benchmark import aggregate, read, recorded, score
from padlock.offline import SCENARIOS

SITL = Path(__file__).resolve().parents[4] / "results/phase2/sitl"


def expected(run, name):
    rows = read(SITL / "campaigns" / f"paired-history-{name}.csv")
    return [r for r in rows if r["run_id"] == run]


def compare(actual, saved):
    for key, value in actual.items():
        if isinstance(value, float):
            assert math.isclose(
                value, float(saved[key]), rel_tol=1e-10, abs_tol=1e-12
            ), key
        else:
            assert saved[key] == ("" if value is None else str(value)), key


@pytest.mark.parametrize(
    "run,nominal_passes",
    [
        ("51844728820", 6),
        ("51846342841", 4),
        ("51846729789", 10),
    ],
)
def test_reproduce_all_scores(tmp_path, run, nominal_passes):
    trials = expected(run, "trials")
    metrics = expected(run, "metrics")
    assert len(trials) == 30 and len(metrics) == 4
    trial_by_id = {(r["controller"], r["scenario"]): r for r in trials}
    metric_by_id = {(r["controller"], r["group"]): r for r in metrics}
    logs = {}
    with ZipFile(SITL / "attempts" / f"{run}.zip") as archive:
        for controller, gain in (("feedback", 1.2), ("baseline", 0.6)):
            rows = []
            for case in SCENARIOS:
                # Only materialize the known scoring inputs under test-owned paths.
                target = tmp_path / controller / case.name
                target.mkdir(parents=True)
                for file in (
                    "attempt.json",
                    "ticks.csv",
                    "truth.csv",
                    "outcome.json",
                    "failure.txt",
                ):
                    name = f"paired/{controller}/{case.name}/{file}"
                    if file != "failure.txt" or name in archive.namelist():
                        (target / file).write_bytes(archive.read(name))
                ticks, outcome = recorded(target.parent, case, gain)
                assert ticks
                key = (controller, case.name)
                logs[key] = ticks
                result = score(case, ticks, outcome, controller, sitl=True)
                compare(result, trial_by_id[key])
                rows.append(result)
            for group in ("nominal", "fault"):
                totals = aggregate(
                    [r for r in rows if r["group"] == group], logs, sitl=True
                )
                compare(totals, metric_by_id[controller, group])
                if controller == "feedback":
                    assert totals["passes"] == (
                        nominal_passes if group == "nominal" else 5
                    )
