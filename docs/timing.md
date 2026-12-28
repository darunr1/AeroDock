# Perception and supervisor timing

Profile a single mission or analyze an existing log. The profiler keeps
measurements in memory and writes `profile.json` after the loop. The
regular offline commands and SITL suite do not enable these probes.
`timing.json` reports milliseconds, sample counts, excluded samples and
unavailable metrics for one attempt. Timing never changes a scoring gate.

## Reproduce without ROS

Use the [offline environment](../README.md) at the repository root.
Each command needs a new output directory.

```bash
export PYTHONPATH=ros2_ws/src/padlock
python -m padlock.timing --offline nominal_01 --output results/timing-offline
python -m padlock.timing --attempt results/phase2/sitl/attempts/51843125751/nominal_01 --output results/timing-archive
```

The first command runs the synthetic image loop and saves its tick CSV
and raw profile. The second reads a historical attempt in place.
[CI run 52382223268](https://github.com/darunr1/AeroDock/actions/runs/52382223268)
generated the examples below. Execution time varies with the host.

### Offline example

The [offline export](../results/phase2/offline/timing-nominal_01.json)
contains 346 controller updates. The simulation advances exactly 50 ms
per update even when the host finishes much sooner. The offline camera
generates an image at the current simulator timestamp. Its zero observation
age follows from that assumption. There is no network transport.

| Metric | Clock | Samples | Missing or invalid | p50 (ms) | p95 (ms) | p99 (ms) |
|---|---|---:|---:|---:|---:|---:|
| Detection | Wall | 212 | 0 | 1.967 | 2.253 | 2.507 |
| Supervisor | Wall | 346 | 0 | 0.006209 | 0.007849 | 0.009106 |
| Controller interval | Wall | 345 | 0 | 1.892 | 2.279 | 2.592 |
| Controller interval | Simulation | 345 | 0 | 50.000 | 50.000 | 50.000 |
| Rendered frame interval | Wall | 211 | 0 | 2.030 | 2.337 | 2.642 |
| Image timestamp interval | Simulation | 211 | 0 | 50.000 | 50.000 | 50.000 |
| Observation age | Simulation | 212 | 0 | 0 | 0 | 0 |

Ubuntu 24.04 runner, AMD EPYC 9V74 with 4 logical CPUs exposed,
Python 3.12.16, NumPy 1.26.4 and OpenCV 4.10.0 with one OpenCV thread.
The median probe floor was 0.000100 ms. This run did not use the onboard
recorder, so saved-frame metrics are unavailable.

### Historical SITL example

The [original attempt](../results/phase2/sitl/attempts/51843125751/nominal_01)
aborted on a wall stall. Its [timing export](../results/phase2/sitl/timing/51843125751-nominal_01.json)
covers the 268 updates logged before termination. A stall that prevents
the next row from being written cannot appear as a completed interval.
Only three guided observations had timestamps. Their percentiles are
descriptive and too sparse to characterize the tail.

| Metric | Clock | Samples | Missing or invalid | p50 (ms) | p95 (ms) | p99 (ms) |
|---|---|---:|---:|---:|---:|---:|
| Controller interval | Wall | 267 | 0 | 83.667 | 123.948 | 128.356 |
| Controller interval | Simulation | 267 | 0 | 52.000 | 52.000 | 52.000 |
| Observation age | Simulation | 3 | 1 | 128.000 | 174.800 | 178.960 |
| Saved frame spacing | Simulation | 56 | 0 | 200.000 | 568.000 | 968.800 |
| Saved frame age | Simulation | 57 | 0 | 64.000 | 96.000 | 118.880 |

The recorder selected 57 images for review. This older attempt lacks
callback timestamps, per-call timings, a probe floor and host metadata.
Those entries stay unavailable. Analysis never substitutes the machine
that happens to read the files.

## Profile one Gazebo mission

Follow the [SITL setup and calibration checks](sitl.md) first. With the
overlay sourced, run one diagnostic. For a headless software-rendered run
use the same environment as calibration.

```bash
LIBGL_ALWAYS_SOFTWARE=1 xvfb-run -a python3 scripts/sitl.py nominal_01 --profile --headless
# Replace UTC with the directory printed by that launch.
python3 -m padlock.timing --attempt results/sitl/UTC/nominal_01 --output results/timing-sitl
```

The launcher restricts profiling to a single mission. The optional
`--record` flag adds image conversion, annotation and JPEG writes.
Record whether it was enabled when comparing runs. Keep the attempt's
`ticks.csv`, `profile.json` and optional `frames.csv` together.

### Gazebo without recording

[Run 52381663728](https://github.com/darunr1/AeroDock/actions/runs/52381663728) · [Revision e7064aa](https://github.com/darunr1/AeroDock/commit/e7064aa197d5835ca6066231c0153651e39a0404) · [Timing and outcome](../results/phase2/sitl/timing/52381663728-nominal_01.json)

The software-rendered PX4 and Gazebo diagnostic completed with confirmed touchdown and disarm. The 579 updates cover 30.056 s of simulation. The controller updated every 52 ms of simulator time at the median, while the host took 86.66 ms between updates. Detection ran 220 times in 240 guided ticks because a fresh observation can be reused. Recording was off, so saved-frame metrics are unavailable.

| Metric | Clock | Samples | Missing or invalid | p50 (ms) | p95 (ms) | p99 (ms) |
|---|---|---:|---:|---:|---:|---:|
| Detection | Wall | 220 | 0 | 2.409 | 5.039 | 14.506 |
| Supervisor | Wall | 579 | 0 | 0.019750 | 0.029235 | 0.036737 |
| Controller interval | Wall | 578 | 0 | 86.663 | 88.248 | 93.147 |
| Controller interval | Simulation | 578 | 0 | 52.000 | 52.000 | 52.000 |
| Camera callback interval | Wall | 596 | 0 | 84.213 | 167.000 | 172.644 |
| Image timestamp interval | Simulation | 596 | 0 | 52.000 | 100.000 | 100.000 |
| Observation age | Simulation | 240 | 0 | 56.000 | 84.200 | 122.440 |

Ubuntu 24.04, AMD EPYC 9V45 96-Core Processor (4 logical CPUs exposed), Python 3.12.3, NumPy 1.26.4, OpenCV 4.6.0 (1 thread). Median probe floor 0.000100 ms.

### Gazebo with recording

[Run 52383875503](https://github.com/darunr1/AeroDock/actions/runs/52383875503) · [Revision 5a041ac](https://github.com/darunr1/AeroDock/commit/5a041ac9ea61098b1fe2f9e5e1f065143d74d0d0) · [Timing and outcome](../results/phase2/sitl/timing/52383875503-nominal_01.json)

The second diagnostic used the same scenario with `--record` added to the command above. Touchdown and disarm were confirmed. The recorder retained 301 images from 611 callbacks. The source intervals include all delivered frames, while the saved-frame intervals only describe the selected images.

| Metric | Clock | Samples | Missing or invalid | p50 (ms) | p95 (ms) | p99 (ms) |
|---|---|---:|---:|---:|---:|---:|
| Detection | Wall | 229 | 0 | 3.312 | 5.053 | 14.961 |
| Supervisor | Wall | 578 | 0 | 0.015484 | 0.023315 | 0.048508 |
| Controller interval | Wall | 577 | 0 | 86.665 | 88.070 | 96.929 |
| Controller interval | Simulation | 577 | 0 | 52.000 | 52.000 | 52.000 |
| Camera callback interval | Wall | 610 | 0 | 83.927 | 164.504 | 173.813 |
| Image timestamp interval | Simulation | 610 | 0 | 52.000 | 100.000 | 100.000 |
| Observation age | Simulation | 242 | 0 | 56.000 | 83.800 | 126.360 |
| Saved frame spacing | Simulation | 300 | 0 | 100.000 | 148.200 | 200.000 |
| Saved frame age | Simulation | 301 | 0 | 52.000 | 76.000 | 80.000 |

Ubuntu 24.04, Intel(R) Xeon(R) 6973P-C (4 logical CPUs exposed), Python 3.12.3, NumPy 1.26.4, OpenCV 4.6.0 (1 thread). Median probe floor 0.000107 ms.

These single attempts are outside the scored campaign. They used different hosts and revisions, so subtracting the two runs cannot isolate recorder overhead. The JSON files preserve the capture settings and revision, assessment, outcome and timing export. Raw logs are in the time-limited Actions artifacts linked from those files.

## How to read the metrics

| Metric | Clock | Measurement |
|---|---|---|
| Detection | Wall | One call to offline `detect` or SITL `estimate`, including retries and rejected detections. Excludes rendering, grayscale conversion and cache hits. |
| Supervisor | Wall | One `Mission.step` offline or `Flight.step` in SITL. Excludes publishing and logging. |
| Controller interval | Both, separately | Adjacent pre-step `wall_s` values or adjacent `sim_s` values across all phases. Each series has at most one fewer interval than updates. |
| Frame delivery | Wall | Adjacent image callbacks, before filtering or caching. Offline this is the handoff from the renderer to the detector. |
| Frame source | Simulation | Differences between source timestamps of delivered frames. The callbacks can include startup frames before the first controller tick. |
| Observation age | Simulation | `sim_s - stamp_s` on each guided tick, including repeated and stale observations with usable stamps. Reusing an image increases its age without adding a detector call. |
| Saved frame spacing and age | Simulation | Differences of `image_sim_s` and the recorder's `tick_sim_s - image_sim_s`. Recording subsamples images. Neither metric measures callback latency. |

Elapsed compute uses the monotonic performance counter. SITL update
intervals use the existing monotonic host clock. Image stamps and
controller simulation time share the simulator epoch. The analysis
subtracts times only within one clock domain and one attempt. No ratio
between wall time and simulation time is assumed.

The export uses linear interpolation at ranks `(n - 1) * p` for
`p = 0.50, 0.95, 0.99`. Invalid, missing, nonfinite and negative values
are excluded and counted. An interval must advance. A zero age or
duration is valid. Adjacent pairs stay in acquisition order, with no
interpolation across missing rows. A metric with no usable samples has
zero count and null percentiles. A missing stream supplies no denominator.

Two performance-counter reads bracket each timed call. Frame callbacks
add a timer read, and the profiler appends samples to lists. The
`probe_floor` distribution times 1,000 wrapped no-ops after the mission.
It excludes list appends, file I/O and scheduling effects outside the
wrapper. No overhead estimate is subtracted. Counts and trajectory
checks are reproducible. Wall percentiles are host observations, with
no real-time guarantee.
