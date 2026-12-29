# AeroDock

AeroDock uses a downward camera and an AprilTag to land a simulated quadrotor on a stationary pad. When the observation expires, the ROS 2 supervisor stops requesting descent. PX4 handles the final landing. The evaluator waits for a fresh landed signal and disarm before crediting a touchdown.

[![Paused simulation showing the masked observation, zero requested descent and recorded track](docs/media/demo-preview.png)](docs/media/aerodock-demo.mp4?raw=true)

**[Watch the 69-second simulation demo](docs/media/aerodock-demo.mp4?raw=true)** · [Full nominal clip](results/phase2/sitl/nominal_01.mp4?raw=true) · [Full interruption clip](results/phase2/sitl/descent_long.mp4?raw=true) · [Evidence and walkthrough](docs/demo.md)

At 0:46 the tag is still visible, but the supervisor has received no observation. It requested zero descent for all 29 masked ticks. Both clips are diagnostics outside the scored campaign.

Run `python scripts/view_results.py` to [explore the recorded trials](docs/viewer.md) with Python 3.12. The viewer needs no simulator or third-party packages.

[Release notes](docs/releases/v0.2.0.md) · [Portfolio overview](docs/portfolio.md) · [Architecture](docs/architecture.md) · [CI](https://github.com/darunr1/AeroDock/actions/workflows/offline.yml)

## Recorded PX4 and Gazebo results

[Campaign 51846729789](docs/nominal-sitl.md) contains 30 scored trials, with the same 15 scenarios for each controller. The primary controller recorded the following results.

| Test | Outcome |
|---|---|
| Nominal landings | **10/10** within 0.25 m. All 10 had measured touchdowns. Median horizontal error was 0.01275 m, RMSE 0.01631 m and maximum 0.03127 m. |
| Interruptions | **5/5** checks passed. Four trials completed successfully. The three-second interruption produced the expected abort and a confirmed fallback landing. |
| Invalid guidance | **0/112** invalid guidance ticks requested positive descent, across 3,530 guided ticks. |

[All scored trials](results/phase2/sitl/campaigns/paired-history-trials.csv) · [Aggregate metrics](results/phase2/sitl/campaigns/paired-history-metrics.csv) · [Complete campaign archive](results/phase2/sitl/attempts/51846729789.zip) · [Calibration](docs/calibration.md)

The [two earlier archived campaigns](docs/flight-log.md) reached 6/10 and 4/10 primary nominal successes. The passing run used Ubuntu 24.04, ROS 2 Jazzy, PX4 v1.16.0 and Gazebo Harmonic 8.16.0 with a 640 × 480 software camera. The evaluator measures position at confirmation, which can lag contact. **A fresh scored campaign on v0.2.0 is pending.** No physical flight or hardware results are claimed.

## Measured offline results

| Controller | Nominal landings | Fault checks | Landings during fault cases | Median nominal time |
|---|---:|---:|---:|---:|
| Feedback, gain 1.2 s⁻¹ | 10/10 | 5/5 | 4/5 | 17.30 s |
| Baseline, gain 0.6 s⁻¹ | 10/10 | 5/5 | 4/5 | 19.10 s |

The primary controller requested descent on **0 of 103 invalid guidance ticks**. Four interruptions ended in recovery. The three-second interruption exceeded the two-second recovery budget and triggered the expected abort. Median nominal horizontal error was 0.000052 m in the idealized plant. Perfect velocity tracking and a synthetic camera make that residual unsuitable for estimating PX4 or aircraft accuracy.

In a separate [100-case seeded stress test](docs/robustness.md), 85 cases landed within 0.25 m and 15 timed out. The supervisor made no positive descent requests on 11,844 invalid guided ticks. [Perception replay](docs/perception-regression.md) and [timing samples](docs/timing.md) cover different questions and report their own conditions.

![Measured offline error, trajectories, state timeline and outcomes](results/phase2/offline/performance.png)

[Experiment report](docs/experiments.md) · [All 30 trials](results/phase2/offline/trials.csv) · [Raw logs](results/phase2/offline/ticks.zip) · [Original M0 run](results/phase2/m0/README.md)

## Reproduce the experiment

For a fresh checkout of the portfolio release, use Python 3.12 with an isolated environment. The offline checks need no ROS or Gazebo installation.

```sh
git clone --branch v0.2.0 --depth 1 https://github.com/darunr1/AeroDock.git
cd AeroDock
```

**PowerShell**

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
.\.venv\Scripts\python.exe scripts/verify_offline.py
```

**Bash**

```bash
python3.12 -m venv .venv
.venv/bin/python -m pip install -r requirements-dev.txt
.venv/bin/python scripts/verify_offline.py
```

The [verifier](scripts/verify_offline.py) runs the main offline checks and writes a new `results/verify-<UTC>` directory. It checks documentation links and lint, runs tests including the 90-slot archive replay, then runs the deterministic regression, paired benchmark, two timing exports and seeded stress cases. It compares the seeded CSV and JSON with the saved references. Host timing varies. [CI](.github/workflows/offline.yml) also runs a separate OpenCV 4.6 calibration job.

For individual `python -m padlock` commands in the guides, activate the environment and set `PYTHONPATH` to `ros2_ws/src/padlock`. The verifier sets it automatically for its subprocesses. Use `python scripts/check_links.py` for a quick documentation check.

## How the system works

AeroDock was previously called PadLock. The Python and ROS 2 packages and ROS topic names retain `padlock`.

The detector estimates pad translation from 36h11 ID 0. The supervisor bounds horizontal velocity, requires sustained alignment and handles stale observations. In SITL, the adapter uses PX4 attitude and local height, requests Offboard and hands terminal landing to PX4. An independent recorder supplies Gazebo model poses to post-run analysis only.

[Architecture and decisions](docs/architecture.md) · [Supervisor](ros2_ws/src/padlock/padlock/mission.py) · [Flight lifecycle](ros2_ws/src/padlock/padlock/flight.py) · [Attribution](docs/attribution.md)

## Linux simulation

Use the [Ubuntu 24.04 setup](docs/sitl.md) in a separate shell. The pinned stack uses ROS 2 Jazzy, Gazebo Harmonic, PX4 v1.16.0, matched px4_msgs and Micro XRCE-DDS Agent v2.4.3. Keep aircraft and radios disconnected. After building and sourcing the ROS overlay, run each gate separately.

```bash
python3 scripts/doctor.py
python3 -m pytest -q -m sitl
python3 scripts/sitl.py calibrate
python3 scripts/sitl.py nominal_01
python3 scripts/sitl.py suite
```

Review every gate in the [test plan](docs/validation.md). The recorded campaign used the [pinned simulation stack](docs/nominal-sitl.md). Keep failures and diagnostic recordings separate from any new scored suite.
