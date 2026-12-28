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


### Third full-campaign failure and launch scheduling follow-up

[PR #3 run 52176973101](https://github.com/darunr1/AeroDock/actions/runs/52176973101) and [PR #5 run 52177133040](https://github.com/darunr1/AeroDock/actions/runs/52177133040) completed all 30 scored slots and the diagnostics. Both full workflows **failed** (even though PR #5's paired evaluator passed). Archived all evaluator tables, events and manifests below; the linked raw artifacts retain the per-attempt logs, truth, captures and original CSV line endings.

| Run | Feedback nominal | Feedback interruption | Baseline nominal | Baseline interruption | Paired evaluator |
| --- | ---: | ---: | ---: | ---: | --- |
| 52176973101 | 9/10 | 4/5 | 9/10 | 3/5 | Failure |
| 52177133040 | 10/10 | 5/5 | 6/10 | 5/5 | Success |

- Run 52176973101: [trials](../results/phase2/sitl/campaigns/52176973101-trials.csv), [metrics](../results/phase2/sitl/campaigns/52176973101-metrics.csv), [events](../results/phase2/sitl/campaigns/52176973101-events.csv), [manifest](../results/phase2/sitl/campaigns/52176973101-manifest.json), [raw paired archive](https://github.com/darunr1/AeroDock/actions/runs/52176973101/artifacts/18003382687) SHA-256 89867b26cbfcc3166ed0f7908d69a34b8f38bd86b606edb04525b213cadcb108.
- Run 52177133040: [trials](../results/phase2/sitl/campaigns/52177133040-trials.csv), [metrics](../results/phase2/sitl/campaigns/52177133040-metrics.csv), [events](../results/phase2/sitl/campaigns/52177133040-events.csv), [manifest](../results/phase2/sitl/campaigns/52177133040-manifest.json), [raw paired archive](https://github.com/darunr1/AeroDock/actions/runs/52177133040/artifacts/18003361969) SHA-256 ab987a37d99e957c851941a2e8ae43318ce26b63e70b6717403b8d62d5e65fa5.

In run 52176973101 the failed jobs were baseline 2/3 and feedback 1/3, plus evaluation. Baseline descent_timeout never armed; its first recorded truth was at sim 15.296 seconds, and the final ground estimate never held all readiness thresholds continuously. The feedback nominal_00 and baseline align_short wall watchdogs recorded 588 ms and 586 ms tick gaps; baseline nominal_05 and feedback align_short lost the clock at 508 ms and 506 ms. In run 52177133040 baseline batches 1 and 2 failed: nominal_01 lost the Gazebo clock, nominal_05 hit the wall watchdog, and nominal_02 and nominal_09 aborted without acquisition. The latter two truth recorders did not start until sim 27.84 and 16.664 seconds respectively; early successful cases usually began recording around 4–5 seconds. This supports reducing serial startup delay, but does not prove the cause of the PX4 estimator errors or the scheduler stalls.

The new runner starts the independent stream checker, truth recorder and controller once Gazebo topics appear, while the pad is spawned. The controller can accumulate the unchanged five-second ground dwell but publishes no setpoints or commands until the launcher atomically releases the matching attempt after successful pad spawn and smoke check, advancing truth and a running GCS. Camera/estimator readiness and all previous watchdogs are still mandatory at launch; diagnostics assert the independent release at arm requests. Calibration and the missing-camera negative diagnostic remain separate. Hosted runs use Linux taskset to separate the controller, clock bridge, DDS agent and stream checker onto one allowed CPU and the simulation/other processes onto the remaining CPUs when four or more are available. This is process affinity, not exclusive host reservation. The software-rendering profile requests 0.50 real-time factor and one rasterizer worker, with the original geometry, camera resolution/rate, physics step, simulated durations, wall timeouts and all scoring gates unchanged. Each attempt retains CPU placement and scheduler/pressure snapshots, including on abort, to investigate any remaining host stalls. The new full campaigns must still pass; no trial may be retried, removed or reclassified.


### Fourth full-campaign calibration failure: pacing incompatibility

[PR #3 run 52182920466](https://github.com/darunr1/AeroDock/actions/runs/52182920466) and [PR #5 run 52183097349](https://github.com/darunr1/AeroDock/actions/runs/52183097349) both failed at the independent stream check before calibration/flight. All 14 batch and diagnostic jobs reported stale/missing/invalid status; PR #5 feedback batch 1 also reported image. Both evaluators rated all 30 planned slots missing/failed (0/10 nominal and 0/5 interruption for each controller). No flight happened, and the full runs remain failed. Local and hosted offline tests and the ROS interfaces were successful. This is a regression introduced by the 0.50 pacing target, not evidence that a flight scenario regressed. Raw artifact links and the complete missing-slot evaluator tables below retain the results.

- Run 52182920466: [trials](../results/phase2/sitl/campaigns/52182920466-trials.csv), [metrics](../results/phase2/sitl/campaigns/52182920466-metrics.csv), [events](../results/phase2/sitl/campaigns/52182920466-events.csv), [manifest](../results/phase2/sitl/campaigns/52182920466-manifest.json), [paired archive](https://github.com/darunr1/AeroDock/actions/runs/52182920466/artifacts/18005271906) SHA-256 b2756e72fe8274ef1118d36627b57d6b411a94d9a685dd4e9ac4658c3a96fb31. [Example raw calibration log](https://github.com/darunr1/AeroDock/actions/runs/52182920466/job/161364382367).
- Run 52183097349: [trials](../results/phase2/sitl/campaigns/52183097349-trials.csv), [metrics](../results/phase2/sitl/campaigns/52183097349-metrics.csv), [events](../results/phase2/sitl/campaigns/52183097349-events.csv), [manifest](../results/phase2/sitl/campaigns/52183097349-manifest.json), [paired archive](https://github.com/darunr1/AeroDock/actions/runs/52183097349/artifacts/18005147641) SHA-256 124e9828043443c5ef3e85bdba4891068fee50cbfab09075160e1e77420c8524.

The pinned [PX4 Commander source](https://github.com/PX4/PX4-Autopilot/blob/6ea3539157ca358c70a515878b77077af7d4611d/src/modules/commander/Commander.cpp) confirms the vehicle status publication period is 500 ms in simulated time, with additional reports on state changes. At 0.50 real-time factor that is a nominal one-second wall interval, exhausting the existing one-second smoke freshness deadline before any scheduler/transport jitter. Restoring the previously calibrated 0.60 target gives a nominal 0.833 s interval; using two rasterizer workers also restores the previously calibrated camera profile. The new pacing guard rejects profiles that leave less than ten percent of the unchanged freshness interval for jitter, and the smoke checker logs per-stream consecutive counts and last advancing interval/age. Unit regressions exercise the 0.50 boundary and restored 0.60 profile. The independently gated concurrent startup and CPU affinity remain in place. No deadline, mission/landing criteria, evidence or required job was relaxed. Actual hosted calibration and the complete flight campaign must still pass.


### Camera delivery investigation, December 27

Both hosted campaigns passed stationary calibration but failed flight validation.
Each evaluator counted all 30 slots. Counts below give nominal and interruption
passes in that order. The original job logs and per-attempt artifacts remain
attached to each run.

- [PR 3](https://github.com/darunr1/AeroDock/actions/runs/52187527310) had
  feedback 4/10 and 2/5, baseline 5/10 and 4/5. Thirteen trials reported
  empty telemetry and both nominal_05 attempts reported wall stalls.
  [Paired archive](https://github.com/darunr1/AeroDock/actions/runs/52187527310/artifacts/18006324450).
- [PR 5](https://github.com/darunr1/AeroDock/actions/runs/52187630860) had
  feedback 9/10 and 3/5, baseline 9/10 and 3/5. Four trials reported empty
  telemetry. Feedback nominal_00 lost the clock and baseline nominal_01 lost
  telemetry or readiness. The missing-camera check passed, but the overall
  diagnostics failed.
  [Paired archive](https://github.com/darunr1/AeroDock/actions/runs/52187630860/artifacts/18007667404).

A failed feedback batch showed an 8.086 s advancing image interval while status
and camera intrinsics were still arriving about every 0.84 and 0.08 s.
The new reliable image reader and overlapping CPU masks target transport loss
and scheduling contention. Neither mechanism is proven to explain every gap.
The independent launch checks, mission watchdogs and scoring remain unchanged.
Only a complete new hosted run can validate this change.

### First-use latency investigation

The [PR 3 run](https://github.com/darunr1/AeroDock/actions/runs/52205178702)
scored 27/30 (feedback 9/10 nominal and 4/5 interruptions, baseline 9/10
and 5/5). Feedback nominal_01 stalled for 371 ms. Feedback align_short
and baseline nominal_05 lost the clock for 508 and 513 ms respectively.
All three last recorded ticks were in TAKEOFF at 5.04–5.31 s. The separate
diagnostics also failed nominal readiness/flight and additional faults.
[Original paired records](https://github.com/darunr1/AeroDock/actions/runs/52205178702/artifacts/18014960798)
remain separate from subsequent attempts.

The six [PR 5 batches](https://github.com/darunr1/AeroDock/actions/runs/52205185650)
reported 28/30 passes. Feedback nominal_01 and baseline nominal_05 missed
the wall deadline during alignment with 414 and 370 ms tick gaps. Both
campaigns recorded all 30 slots without the previous empty telemetry symptom.

The follow-up targets cold execution paths. Before ROS initialization the
controller exercises detection and pose estimation on synthetic images and
discards the results. A mismatch fails startup. The hosted software renderer
requests faster shader compilation at the possible expense of steady-state
speed. Observation time is logged separately from tick gaps. These are
hypotheses, not proof of the cause. No warm-up flight, retry, deadline change
or scoring exemption is used. Full calibration and all live checks must pass.


### December 27, failed preflight batches

[PR 3](https://github.com/darunr1/AeroDock/actions/runs/52210291843) passed
25/30 planned slots. Baseline batch 2 failed before flight. The evaluator
returned success because it enforced primary performance alone.
[PR 5](https://github.com/darunr1/AeroDock/actions/runs/52210300052) passed
20/30. Baseline batch 1 and feedback batch 2 failed before flight. Both
diagnostics jobs passed. All 45 executed slots passed. The missing 15 slots
remain failures. The original per-job logs and archives are linked above.

The three failing readiness checks logged status intervals of 1.529, 1.612
and 1.533 wall seconds. Image intervals were 0.154, 0.164 and 0.151 seconds.
At 20 simulated frames per second these intervals suggest slow simulation.
The hosted profile restores normal shader optimization and uses three raster
workers. Keep the one-second freshness limit and all flight gates unchanged.
The paired evaluator now rejects incomplete executions for either controller
after writing evidence, including when feedback alone meets all performance
criteria. The hosted campaigns must verify the revised profile.
