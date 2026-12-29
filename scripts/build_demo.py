"""Assemble the two archived diagnostics with FFmpeg. No generated camera frames."""

import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import sys
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "ros2_ws/src/padlock"))

from padlock.evidence import CLIPS, table  # noqa: E402

SITL = ROOT / "results/phase2/sitl"
NAVY = "0d1a2b"
DARK = "081322"
WHITE = "eff6ff"
MUTED = "aec2d7"
MINT = "57e2bb"
AMBER = "ffba70"


def source(run):
    prefix, revision, digest = CLIPS[run]
    name = prefix.split("/")[-1]
    video = SITL / (name + ".mp4")
    if hashlib.sha256(video.read_bytes()).hexdigest() != digest:
        raise ValueError(f"Changed recording for {run}")
    with ZipFile(SITL / "attempts" / (run + ".zip")) as archive:
        meta = json.loads(archive.read(prefix + "/attempt.json"))
        result = json.loads(archive.read(prefix + "/assessment.json"))
        ticks = table(archive.read(prefix + "/ticks.csv"))
        frames = table(archive.read(prefix + "/frames.csv"))
    if (
        meta["revision"] != revision
        or meta["case"]["name"] != name
        or result["scenario"] != name
        or result["outcome"] != "COMPLETE"
        or not result["confirmed"]
        or not result["passed"]
    ):
        raise ValueError(f"Unexpected diagnostic for {run}")
    phases = {row["sim_s"]: row["phase"] for row in ticks}
    if not frames or any(
        phases.get(row["tick_sim_s"]) != row["phase"] for row in frames
    ):
        raise ValueError(f"Frame index does not match ticks for {run}")
    drops = [t for t in ticks if t["dropout"] == "1"]
    if len(drops) != (29 if name == "descent_long" else 0) or any(
        float(t["cmd_d_mps"]) != 0 or t["phase"] != "RECOVER" for t in drops
    ):
        raise ValueError(f"Interruption evidence changed for {run}")
    confirmed = next(t["time_s"] for t in ticks if t["confirmed"] == "1")
    disarmed = next(
        t["time_s"] for t in ticks if t["confirmed"] == "1" and t["armed"] == "0"
    )
    return (
        video,
        float(confirmed),
        float(disarmed),
        100 * result["touchdown_error_m"],
    )


def text(label, x, y, size, ink=WHITE, *, bold=False, when=None):
    font = "/usr/share/fonts/truetype/dejavu/DejaVuSans" + (
        "-Bold.ttf" if bold else ".ttf"
    )
    line = (
        f"drawtext=fontfile='{font}':text='{label}':fontsize={size}:"
        f"fontcolor=0x{ink}:x={x}:y={y}"
    )
    if when:
        start, end = when
        line += f":enable='gte(t,{start})*lt(t,{end})'"
    return line


def box(x, y, w, h, ink):
    return f"drawbox=x={x}:y={y}:w={w}:h={h}:color=0x{ink}:t=fill"


def header(run, title):
    return [
        box(0, 0, 1280, 54, DARK),
        text("AeroDock", 42, 15, 24, MINT, bold=True),
        text(title, 225, 19, 17, WHITE, bold=True),
        text(
            f"SIMULATION    /    RUN {run}    /    POSTPROCESSED OVERLAYS",
            "w-tw-42",
            20,
            16,
            MUTED,
        ),
    ]


def footage(run, title, captions):
    return [
        f"pad=1280:720:128:56:0x{NAVY}",
        *header(run, title),
        box(0, 656, 1280, 64, DARK),
        *[
            text(label, "(w-tw)/2", 676, 23, ink, when=(a, b))
            for a, b, label, ink in captions
        ],
    ]


def result_card(run, title, data, summary):
    _, confirmed, disarmed, error = data
    labels = [
        ("PX4 landing confirmation", f"{confirmed:.3f} s"),
        ("Disarmed", f"{disarmed:.3f} s"),
        ("Horizontal error", f"{error:.2f} cm"),
    ]
    items = [
        *header(run, title),
        text("RECORDED OUTCOME    /    COMPLETE", 80, 129, 22, MINT, bold=True),
        text(summary, 80, 193, 41, WHITE, bold=True),
        box(80, 295, 1120, 2, "2d455c"),
        box(80, 490, 1120, 2, "2d455c"),
        text(
            "Error uses the Gazebo position at the first confirmed landed sample.",
            80,
            541,
            23,
            WHITE,
        ),
        text(
            "Diagnostic run only     /     Simulation seconds     /     Outside the scored campaign",
            80,
            608,
            19,
            MUTED,
        ),
    ]
    for x, (label, value) in zip((80, 490, 864), labels):
        items.extend(
            [text(label, x, 348, 22, MUTED), text(value, x, 398, 41, MINT, bold=True)]
        )
    return items


def build(output):
    nominal, recovery = "51843723339", "51845597550"
    first, second = source(nominal), source(recovery)
    a, b = "01    /    NOMINAL", "02    /    INTERRUPTION"
    intro = [
        "trim=start=26.4",
        "setpts=PTS-STARTPTS",
        "trim=end_frame=1",
        "crop=480:480:104:60",
        f"pad=1280:720:734:118:0x{DARK}",
        *header(nominal, "CAMERA STILL"),
        box(66, 153, 62, 6, MINT),
        text("AeroDock", 62, 206, 82, WHITE, bold=True),
        text("AprilTag precision landing", 66, 333, 37, WHITE, bold=True),
        text("What happens when the tag signal", 66, 420, 29, MUTED),
        text("drops out during descent?", 66, 466, 29, MUTED),
        text("PX4 SITL     /     GAZEBO     /     ROS 2", 66, 571, 21, MINT, bold=True),
        "loop=loop=99:size=1:start=0",
        "setpts=N/(25*TB)",
    ]
    normal = footage(
        nominal,
        a,
        [
            (
                0,
                5.5,
                "A downward camera looks for AprilTag 0 on a stationary pad.",
                WHITE,
            ),
            (
                5.5,
                10.5,
                "Brief detection losses interrupt alignment. Watch the mission state.",
                WHITE,
            ),
            (
                10.5,
                15.5,
                "Descent requires a fresh observation and a sustained alignment.",
                MINT,
            ),
            (
                15.5,
                19.8,
                "The ground track is for review only. Guidance uses the camera and PX4.",
                WHITE,
            ),
            (
                19.8,
                24,
                "PX4 takes over for landing. The log must still confirm touchdown and disarm.",
                WHITE,
            ),
        ],
    )
    interrupt = footage(
        recovery,
        b,
        [
            (
                0,
                5.5,
                "Same camera and pad. This trial starts from a different offset.",
                WHITE,
            ),
            (
                5.5,
                10.6,
                "Watch the down request when the supervisor loses its observation.",
                WHITE,
            ),
            (10.6, 11.55, "Observation masked at the supervisor input.", AMBER),
            (
                11.55,
                16,
                "The tag returns to guidance. Alignment restarts before descent resumes.",
                MINT,
            ),
            (
                16,
                20,
                "The 1.5 s interruption ended inside the 2 s recovery budget.",
                WHITE,
            ),
            (
                20,
                24,
                "PX4 enters AUTO_LAND and the land detector confirms touchdown.",
                WHITE,
            ),
        ],
    )
    pause = footage(
        recovery,
        "02    /    PAUSED FRAME",
        [
            (
                0,
                4,
                "The tag is visible. Guidance received no observation and requested zero descent.",
                AMBER,
            ),
        ],
    )
    graph = []

    def segment(input_name, filters, name):
        graph.append(input_name + ",".join(filters) + "[" + name + "]")

    segment("[0:v]", ["fps=25", "split=2[introSrc]"], "first")
    segment("[introSrc]", intro, "opening")

    def excerpt(start, end):
        return [f"trim=start={start}:end={end}", "setpts=PTS-STARTPTS"]

    segment("[first]", excerpt(8, 32) + normal, "approach")
    segment(
        "",
        [f"color=c=0x{NAVY}:s=1280x720:r=25:d=6"]
        + result_card(nominal, a, first, "The nominal trial landed inside the ring."),
        "nominalResult",
    )
    segment("[1:v]", ["fps=25", "split=3[before][still]"], "after")
    segment("[before]", excerpt(8, 18.6) + interrupt, "loss")
    segment(
        "[still]",
        excerpt(18.6, 18.64)
        + ["loop=loop=74:size=1:start=0", "setpts=N/(25*TB)"]
        + pause,
        "hold",
    )
    segment(
        "[after]",
        ["trim=start=18.6:end=32", "setpts=PTS-STARTPTS+10.6/TB"]
        + interrupt
        + ["setpts=PTS-STARTPTS"],
        "resume",
    )
    segment(
        "",
        [f"color=c=0x{NAVY}:s=1280x720:r=25:d=8"]
        + result_card(recovery, b, second, "Zero down request on all 29 masked ticks."),
        "recoveryResult",
    )
    graph.append(
        "[opening][approach][nominalResult][loss][hold][resume][recoveryResult]concat=n=7:v=1:a=0[out]"
    )
    subprocess.run(
        [
            "ffmpeg",
            "-hide_banner",
            "-loglevel",
            "error",
            "-n",
            "-i",
            str(first[0]),
            "-i",
            str(second[0]),
            "-filter_complex",
            ";".join(graph),
            "-map",
            "[out]",
            "-an",
            "-c:v",
            "libx264",
            "-preset",
            "medium",
            "-crf",
            "22",
            "-pix_fmt",
            "yuv420p",
            "-movflags",
            "+faststart",
            "-metadata",
            "title=AeroDock | PX4 and Gazebo simulation",
            str(output),
        ],
        check=True,
    )

    duration = subprocess.check_output(
        [
            "ffprobe",
            "-v",
            "error",
            "-show_entries",
            "format=duration",
            "-of",
            "default=nw=1:nk=1",
            str(output),
        ],
        text=True,
    )
    if abs(float(duration) - 69) > 0.04:
        raise ValueError(f"Unexpected demo duration {duration.strip()} s")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path, help="New MP4 path")
    build(parser.parse_args().output)
