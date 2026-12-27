# Clean-checkout environment audit

## Verification boundary

| Environment | Evidence | Result |
| --- | --- | --- |
| Debian 13 x86_64 / Python 3.12.16 | Fresh clone of `main` at `b8f0e79d2eaa069b58bf7013bd9f16efb51f63b7`, then proposed diagnostic changes; isolated new venv | 69 offline tests passed, 3 SITL tests deselected |
| Hosted Ubuntu 24.04 / Python 3.12.3 | [Run 51846729789, feedback batch 1](https://github.com/darunr1/AeroDock/actions/runs/51846729789/job/160289884732), source `64018c835fa671607f9fb15ae6eb08bb0f7bdc76` | 3 ROS interface tests and 34 focused tests passed; calibration and full suite completed |
| Current Debian host, SITL mode | New doctor and build script | Correctly refused: unsupported distribution, ROS, Gazebo, agent, PX4 and message checkout absent |
| Native Ubuntu 24.04, WSL2, Windows offline | No run of these changes | Not verified |

The hosted run used a fresh **repository checkout** but restored upstream PX4, DDS Agent and px4_msgs build caches. It did not test a cold-cache dependency build or the proposed doctor changes. The SITL workflow now runs on PRs changing setup infrastructure, preserving the environment record even when setup fails.

## Offline executed commands

From a new checkout, using the proposed changes and no system site-packages:

```bash
python3.12 -m venv .venv
.venv/bin/python -m pip install -r requirements-dev.txt
.venv/bin/python scripts/doctor.py --offline
.venv/bin/python -m ruff check ros2_ws/src/padlock scripts simulation
.venv/bin/python -m pytest -q -m "not sitl"
python scripts/check_links.py
export PYTHONPATH=ros2_ws/src/padlock
.venv/bin/python -m padlock.offline --output results/setup-audit-regression
.venv/bin/python -m padlock.benchmark --output results/setup-audit-benchmark
```

Direct pins: NumPy 1.26.4, OpenCV headless 4.10.0.84 (cv2 4.10.0), pytest 8.4.2, matplotlib 3.10.3, pyparsing 3.2.3 and ruff 0.11.12. All matched. Resolved transitive dependencies were not locked; [pip freeze](setup-audit-pip-freeze.txt) is captured as an observation, not a new lockfile.

## Hosted SITL environment

These are observed versions from the job log and feedback batch 1 package inventory in the paired evaluation artifact, not promises about future apt installs. The three upstream git pins and the models submodule are checked explicitly by the build and doctor.

| Component | Observed |
| --- | --- |
| Ubuntu / kernel | 24.04 / 7.0.0-1018-aws (x86_64) |
| Python / compiler | 3.12.3 / GCC 13.3.0 |
| Git | 2.56.1 |
| ROS 2 rclpy | 7.1.13-1noble.20261212.151636 |
| ros_gz_bridge | 1.0.25-1noble.20261212.155426 |
| Gazebo Harmonic | gz-sim 8.16.0 |
| Gazebo Python transport / messages | 13.7.1 / 10.4.0 |
| OpenCV / NumPy | 4.6.0 / 1.26.4 |
| pytest / matplotlib (apt) | 7.4.4 / 3.6.3 |
| PX4 v1.16.0 | `6ea3539157ca358c70a515878b77077af7d4611d` |
| Gazebo models | `e05f4312d3f28aa621157610584a4870406cb6d3` |
| px4_msgs | `392e831c1f659429ca83902e66820d7094591410` |
| Agent v2.4.3 | `73622810d984349b80bbac0ef55fc0b694d62222` |

The exact install commands are in the [workflow at the tested revision](https://github.com/darunr1/AeroDock/blob/64018c835fa671607f9fb15ae6eb08bb0f7bdc76/.github/workflows/sitl.yml). After cache restore and package installation, the host executed:

```bash
source /opt/ros/jazzy/setup.bash
sudo cmake --build ~/Micro-XRCE-DDS-Agent/build --target install
sudo ldconfig
bash scripts/build_ros.sh
source ros2_ws/install/setup.bash
python3 -m pytest -q -m sitl
python3 -m pytest -q ros2_ws/src/padlock/test/{test_calibration,test_evaluation,test_flight}.py
source scripts/harmonic.sh
python3 scripts/doctor.py
xvfb-run -a python3 scripts/sitl.py calibrate --headless
xvfb-run -a python3 scripts/sitl.py suite --headless --batch 1
```

The other batches used the same commands with their own batch/controller selection. See [runbook](sitl.md) for the installation steps from a cold checkout, rendering flags and troubleshooting. Keep the run artifacts on failures; a successful prerequisite check alone is not flight evidence.


## December 27 hosted failures and follow-up

The first cold-cache PR run ([52056339344](https://github.com/darunr1/AeroDock/actions/runs/52056339344)) completed the builds, ROS tests, stationary calibration and diagnostics. Its paired flight campaign **failed**: feedback nominal 9/10, feedback interruptions 1/5; baseline nominal 10/10, baseline interruptions 4/5. The evaluator exited 1. The companion PR run [52056927833](https://github.com/darunr1/AeroDock/actions/runs/52056927833) also failed (feedback 8/10 nominal and 4/5 interruptions; baseline 9/10 and 3/5). Both recorded zero invalid positive-down commands. They remain separate campaigns; neither is substituted for the December 25 pass.

The new mitigation targets symptoms in the failure logs: pre-arm settling timeouts, camera/clock timing and wall stalls. For hosted SITL (not physical-flight firmware), clock and camera subscriptions now retain only the latest unread sample, duplicate images cannot refresh observation age, and pre-arm readiness requires a fresh camera pair and five seconds of continuously settled estimates. Startup can wait up to 120 wall seconds without arming; active flight retains its separate existing 240 wall-second cap. The 350 ms wall watchdog, simulation-time limits, readiness velocity/tilt limits, 200 ms observation age, gains, and all scoring gates remain unchanged. No retries or missing-slot exclusions are added. The expanded SITL path filter covers the runner and simulator/controller source so code changes cannot silently bypass the live gate.

These are hypotheses and regression-tested changes, not a proven fix for host scheduling or estimator drift. The new full hosted campaign must pass and all attempt artifacts must be retained before declaring the mitigation validated.

### Second full-campaign failure and follow-up

The exact-head runs [52133778510 (PR #3)](https://github.com/darunr1/AeroDock/actions/runs/52133778510) and [52133900370 (PR #5)](https://github.com/darunr1/AeroDock/actions/runs/52133900370) also **failed**. The paired-evaluation archives (artifact IDs 17985927895 and 17987105662) retain every planned slot, raw ticks, independent truth and logs. Neither campaign is a passing validation.

| Run | Feedback nominal | Feedback interruption | Baseline nominal | Baseline interruption | Paired evaluator |
| --- | ---: | ---: | ---: | ---: | --- |
| 52133778510 | 9/10 | 3/5 | 8/10 | 5/5 | Failure |
| 52133900370 | 5/10 | 5/5 | 3/10 | 5/5 | Failure |

The separate diagnostic jobs passed. In PR #3, baseline batch 1 and feedback batches 2 and 3 failed; in PR #5, baseline batches 1 and 2 and feedback batch 1 failed. Recorded faults included startup timeouts with camera and PX4 messages present, a stale/invalid position stream at startup, 0.50–0.51 s clock outages, 0.57–0.58 s wall tick gaps and PX4 compass/accelerometer warnings followed by takeoff drift, aborts or landing timeouts. Several failed takeoffs never produced a valid visual guidance tick. The logs do not establish one common root cause.

The follow-up isolates the five-second estimator settling dwell from asynchronous camera-pair availability; arming still requires both, now also checking image payload and calibrated intrinsics. Valid duplicate smoke-test samples cannot count toward the three advancing samples or extend freshness; invalid or regressed samples still invalidate the stream and cannot lower its timestamp high-water mark. The smoke checker subscribes to the latest unread samples. Hosted software rendering requests 0.55 real-time factor rather than 0.6, and the mission limits OpenCV to one worker to reduce resource pressure. The same camera resolution, sensor update rate in simulation time, all flight watchdogs and simulated deadlines, case definitions, landing error thresholds, paired evaluation and full evidence retention are unchanged. These changes are hypotheses to be validated on the next full campaign, not evidence of a pass. A slower host may still fail any existing wall-time limit.
