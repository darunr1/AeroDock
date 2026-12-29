"""Read the saved campaign tables and telemetry. Never run or rescore a trial."""

import csv
import hashlib
import io
import json
import math
import zlib
from pathlib import Path
from types import SimpleNamespace
from zipfile import BadZipFile, ZipFile

from .truth import join_truth

# The same scenario appears in several runs. Only these exact attempts have clips.
CLIPS = {
    "51845597550": (
        "20261225T204935.627418Z/descent_long",
        "cb6e723b735771a9e63574f5ad6e2783b14bb907",
        "1debc21ec1d4fabc56ce1b4f6f8016122e7367092d192abc0ff327c8fe43f91f",
    ),
    "51843723339": (
        "20261225T203240.273407Z/nominal_01",
        "7f1cba348200ada30c8bdde0b205651e572158c3",
        "56e25283f53ccb276cc88a2c0f8997196f26ed54ed76fc8a8f6f328767c7fd83",
    ),
}
READ_ERRORS = (
    OSError,
    BadZipFile,
    KeyError,
    ValueError,
    TypeError,
    csv.Error,
    EOFError,
    zlib.error,
    OverflowError,
    RuntimeError,
)


def number(value):
    try:
        x = float(value)
        return x if math.isfinite(x) else None
    except (TypeError, ValueError, OverflowError):
        return None


def flag(value):
    return {"1": True, "0": False, "True": True, "False": False}.get(str(value))


def table(data):
    return list(csv.DictReader(io.StringIO(data.decode("utf-8-sig")), strict=True))


def read_ticks(rows, notes):
    """Keep missing values distinct from zero and reject non-advancing time."""
    ticks = []
    for row in rows:
        t = number(row.get("time_s"))
        if t is None or t < 0 or (ticks and t <= ticks[-1]["t"]):
            notes.add("Skipped missing or non-advancing timestamps.")
            continue
        if ticks and t - ticks[-1]["t"] > 0.2:
            notes.add("Telemetry gap over 200 ms.")
        guided = flag(row.get("guided"))
        valid = flag(row.get("valid"))
        status = "unknown"
        if guided is False:
            status = "inactive"
        elif guided and valid is not None:
            status = "valid" if valid else "invalid"
        tick = dict(
            t=t,
            phase=row.get("phase") or "UNKNOWN",
            observation=status,
            masked=flag(row.get("dropout")),
            down=number(row.get("cmd_d_mps")),
            n=number(row.get("true_n_m")),
            e=number(row.get("true_e_m")),
        )
        if tick["phase"] == "UNKNOWN" or status == "unknown" or tick["down"] is None:
            notes.add("Some telemetry fields are unavailable.")
        if tick["n"] is None or tick["e"] is None:
            notes.add("Some positions are unavailable. Gaps are left blank.")
        ticks.append(tick)
    if not ticks:
        notes.add("No usable telemetry for this trial.")
    return ticks


def trial(summary, archive, prefix, *, offline=False, clip=None):
    """The saved assessment survives missing logs. Never infer a score from a trace."""
    notes = set()
    rows, video = [], None
    try:
        if archive is None:
            raise ValueError("archive unavailable")
        if offline:
            rows = table(archive.read(prefix + ".csv"))
        else:
            meta = json.loads(archive.read(prefix + "/attempt.json"))
            if (
                not isinstance(meta, dict)
                or not isinstance(meta.get("case"), dict)
                or meta["case"].get("name") != summary["scenario"]
                or meta.get("revision") != summary.get("revision")
                or (summary.get("utc") and meta.get("utc") != summary["utc"])
            ):
                raise ValueError("inconsistent attempt")
            rows = table(archive.read(prefix + "/ticks.csv"))
            if clip:
                summary = {**summary, "utc": meta.get("utc")}
                path, digest = clip
                if (
                    path.is_file()
                    and hashlib.sha256(path.read_bytes()).hexdigest() == digest
                ):
                    video = "phase2/sitl/" + path.name
                else:
                    notes.add("Recording missing or changed.")
            case = meta["case"]
            offset = SimpleNamespace(
                start_n=float(case["start_n"]), start_e=float(case["start_e"])
            )
            truth = table(archive.read(prefix + "/truth.csv"))
            join_truth(rows, truth, offset)
    except READ_ERRORS:
        notes.add("Incomplete or inconsistent archive. Check the source logs.")
    ticks = read_ticks(rows, notes)
    if ticks and (duration := number(summary.get("duration_s"))) is not None:
        if abs(ticks[-1]["t"] - duration) > 0.001:
            notes.add("Trace length differs from the recorded duration.")
    if not summary.get("outcome") or flag(summary.get("passed")) is None:
        notes.add("Assessment unavailable or incomplete.")
    return dict(
        scenario=summary["scenario"],
        controller=summary["controller"],
        outcome=summary.get("outcome") or "UNKNOWN",
        reason=summary.get("reason") or "",
        passed=flag(summary.get("passed")),
        landing=flag(summary.get("landing_success")),
        error=number(summary.get("touchdown_error_m")),
        duration=number(summary.get("duration_s")),
        revision=str(summary.get("revision") or ""),
        utc=str(summary.get("utc") or ""),
        ticks=ticks,
        notes=sorted(notes),
        video=video,
    )


def load(root: Path):
    """Read only repository evidence under results/phase2, without extracting ZIPs."""
    campaigns, warnings = [], []
    sitl = root / "sitl"
    attempts = sitl / "attempts"

    def ledger(path):
        try:
            rows = table(path.read_bytes())
            if not rows:
                raise ValueError("empty table")
            return rows
        except READ_ERRORS:
            warnings.append(f"Cannot read {path.name}.")
            return []

    def open_archive(path):
        try:
            return ZipFile(path)
        except READ_ERRORS:
            warnings.append(f"Cannot read {path.name}.")
            return None

    def add(label, path, trials):
        if trials:
            campaigns.append(
                dict(
                    label=label,
                    trials=trials,
                    source="phase2/" + path.relative_to(root).as_posix()
                    if path.is_file()
                    else None,
                )
            )

    for run, (prefix, revision, digest) in CLIPS.items():
        path = attempts / f"{run}.zip"
        scenario = prefix.split("/")[-1]
        summary = dict(scenario=scenario, controller="feedback", revision=revision)
        archive = open_archive(path)
        if archive:
            try:
                assessment = json.loads(archive.read(prefix + "/assessment.json"))
                if (
                    not isinstance(assessment, dict)
                    or assessment.get("scenario") != scenario
                    or assessment.get("controller") != "feedback"
                ):
                    raise ValueError("wrong diagnostic")
                summary = {**assessment, **summary}
            except READ_ERRORS:
                warnings.append(f"Missing assessment for {run}.")
        clip = (sitl / f"{scenario}.mp4", digest)
        add(f"Diagnostic · {run}", path, [trial(summary, archive, prefix, clip=clip)])
        if archive:
            archive.close()

    groups = {}
    for row in ledger(sitl / "campaigns/paired-history-trials.csv"):
        run = row.get("run_id") or ""
        if not run.isdecimal() or not row.get("scenario") or not row.get("controller"):
            warnings.append("Skipped an unidentified campaign row.")
            continue
        groups.setdefault(run, []).append(row)
    groups["offline"] = ledger(root / "offline/trials.csv")
    for run in sorted(groups, key=lambda key: (key != "offline", key), reverse=True):
        offline = run == "offline"
        path = root / "offline/ticks.zip" if offline else attempts / f"{run}.zip"
        archive = open_archive(path)
        trials = []
        for row in groups[run]:
            if not row.get("scenario") or not row.get("controller"):
                warnings.append("Skipped an unidentified trial.")
                continue
            key = f"{row['controller']}/{row['scenario']}"
            prefix = key if offline else "paired/" + key
            trials.append(trial(row, archive, prefix, offline=offline))
        if archive:
            archive.close()
        add(
            "Offline · paired model" if offline else f"Scored SITL · {run}",
            path,
            trials,
        )
    return dict(campaigns=campaigns, warnings=sorted(set(warnings)))


def render(template, data):
    # JSON is embedded in a script element. Never let a log close the element.
    encoded = json.dumps(data, allow_nan=False, separators=(",", ":")).replace(
        "<", r"\u003c"
    )
    return template.replace("<!--EVIDENCE-->", encoded)
