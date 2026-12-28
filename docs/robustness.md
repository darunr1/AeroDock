# Seeded offline stress test

**85 of 100 cases landed inside 0.25 m.** The other 15 reached the
90 s mission deadline. No invalid guidance tick requested descent.
This experiment measures the supervisor under a synthetic sensor model.
It cannot estimate PX4, Gazebo or aircraft performance.

[All 100 cases](../results/phase2/offline/robustness/cases.csv) ·
[Configuration and counts](../results/phase2/offline/robustness/summary.json) ·
[Original run](https://github.com/darunr1/AeroDock/actions/runs/52379979005)

| Outcome | Cases | 95% Wilson interval |
|---|---:|---:|
| Complete and within radius | 85 | 76.72–90.69% |
| Abort | 15 | 9.31–23.28% |

All 15 aborts were mission timeouts. Acquisition timeout, recovery timeout,
other abort and touchdown outside the radius each occurred zero times.
Aborted cases have no touchdown residual. The intervals treat cases as
independent draws from the configured mixture. Ticks within a case are
correlated. The intervals exclude model error and changes to the mixture.

| Configured frame drop probability | Cases | Successes | Mission timeouts |
|---|---:|---:|---:|
| 1–5% | 28 | 28 | 0 |
| 6–10% | 20 | 20 | 0 |
| 11–15% | 26 | 26 | 0 |
| 16–20% | 26 | 11 | 15 |

Of 84,364 guided ticks, 11,844 lost their frame. Those accounted for
all 11,844 invalid observations, with zero positive down commands.
After a loss in alignment or descent, the supervisor requires a fresh
0.5 s alignment dwell. Repeated losses can consume the mission budget
even without a single long outage. The bins describe this sample only.
The other inputs varied too, so 16% is not an inferred failure threshold.

## Model and replay

From the repository root after the [offline setup](../README.md), choose
new output directories. The reference used Ubuntu 24.04, Python 3.12.16,
NumPy 1.26.4 and OpenCV 4.10.0 with one OpenCV thread.

```bash
export PYTHONPATH=ros2_ws/src/padlock
python -m padlock.robustness --seed 20261228 --count 100 --output results/stress
diff -u results/phase2/offline/robustness/cases.csv results/stress/cases.csv
diff -u results/phase2/offline/robustness/summary.json results/stress/summary.json
# Reproduce the first timeout on its own
python -m padlock.robustness --seed 20261230 --count 1 --output results/timeout
```

Each case uses its own integer seed (first seed plus zero-based index).
The CSV stores that seed, starting offset and three variation parameters.
The JSON fixes the controller, camera, nominal period and success radius
for all rows. Configuration draws are discrete uniform and independent.

- Pick one of the ten original starts with replacement. Integrate commands
  with ideal velocity tracking and the original mock landing procedure.
- Pick a jitter limit from 1 to 10 ms. Each update draws an integer interval
  uniformly from 50 ms plus or minus that limit. The simulated clock and
  plant advance together. Host execution time never enters this clock.
- Pick a drop probability in whole percentage points from 1 to 20. At each
  guided tick, independently discard the frame or render and decode it.
  A drop supplies no observation. There is no buffering or retransmission.
- Pick a noise bound from 5 to 35 mm. Add independent uniform errors
  between the negative and positive bound to decoded north, east and depth.
  Pixels, ID and timestamp are unchanged. Missing detections remain missing.

Tick draws use a separate Python random stream seeded with `ticks:<seed>`.
The standalone command returns a failure for any descent on invalid
guidance. CI also compares both full outputs with the saved reference.
Keep expected stress aborts separate from the original [deterministic comparison](experiments.md), whose scenarios and pass conditions are unchanged.
