# Scored nominal SITL validation

**Latest archived full campaign: PASS.** The 10 nominal primary slots in [GitHub Actions run 51846729789](https://github.com/darunr1/AeroDock/actions/runs/51846729789), acquired 2026-12-25 UTC at commit [64018c835fa671607f9fb15ae6eb08bb0f7bdc76](https://github.com/darunr1/AeroDock/commit/64018c835fa671607f9fb15ae6eb08bb0f7bdc76), were independently rescored from the original tick, outcome and independent Gazebo truth logs. This is a publication of an existing live run, not a new flight executed by the report author. At the time this evidence was first published, the simulation source in main was unchanged from the campaign; documentation and offline tests have changed.

The source uses Ubuntu 24.04, ROS 2 Jazzy, Python 3.12.3, Gazebo Harmonic 8.16.0, PX4 v1.16.0 at `6ea3539157ca358c70a515878b77077af7d4611d`, px4_msgs `392e831c1f659429ca83902e66820d7094591410`, models `e05f4312d3f28aa621157610584a4870406cb6d3`, and DDS agent `73622810d984349b80bbac0ef55fc0b694d62222`. Software rendering used 640 × 480, 20 Hz requested capture and a 0.6 target real-time factor. Each host verified the streams and stationary fixture before flight. Source timestamps are in each attempt.json and [all-slot ledger](../results/phase2/sitl/campaigns/paired-history-trials.csv).

## Nominal outcomes

| Case | Attempt start UTC (Dec 25) | Terminal outcome | Confirmed touchdown + disarm | Error (m) | Duration (sim s) |
| --- | --- | --- | --- | ---: | ---: |
| nominal_00 | 20:58:03.661 | COMPLETE | Yes | 0.00381 | 25.064 |
| nominal_01 | 20:59:11.965 | COMPLETE | Yes | 0.02249 | 28.756 |
| nominal_02 | 21:00:22.979 | COMPLETE | Yes | 0.00475 | 30.108 |
| nominal_03 | 21:01:32.804 | COMPLETE | Yes | 0.01426 | 30.212 |
| nominal_04 | 21:02:46.139 | COMPLETE | Yes | 0.01911 | 30.628 |
| nominal_05 | 20:58:24.177 | COMPLETE | Yes | 0.01718 | 30.836 |
| nominal_06 | 20:59:38.562 | COMPLETE | Yes | 0.00858 | 29.460 |
| nominal_07 | 21:00:49.647 | COMPLETE | Yes | 0.00864 | 28.964 |
| nominal_08 | 21:02:03.140 | COMPLETE | Yes | 0.03127 | 31.720 |
| nominal_09 | 21:03:15.674 | COMPLETE | Yes | 0.01124 | 30.916 |

| Controller | Planned | Confirmed / measurable | Successes | Median (m) | RMSE (m) | Maximum (m) | Median duration (sim s) |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Feedback (1.2 s⁻¹) | 10 | 10 / 10 | 10 | 0.01275 | 0.01631 | 0.03127 | 30.160 |
| Baseline (0.6 s⁻¹) | 10 | 10 / 10 | 10 | 0.02257 | 0.02517 | 0.04811 | 29.030 |

The primary gate requires at least 9/10 successful COMPLETE landings within 0.25 m and median error ≤0.15 m across **all measurable confirmed touchdowns**, including aborts. All 10 latest primary attempts passed; no missing truth. The 10 start-to-terminal durations include prestream and confirmation. There were 0 invalid positive-down commands among 2,372 guided ticks (8 invalid); fault ticks are scored separately. The same run contains five scored interruptions per controller, not replacements for nominal misses.

## Earlier attempts remain in the record

| Run | Primary success / planned | Confirmed / measurable | Median (m) | RMSE (m) | Max (m) | Median time (sim s) | Nominal gate |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| [51844728820](https://github.com/darunr1/AeroDock/actions/runs/51844728820) | 6/10 | 9/9 | 0.02543 | 1.31109 | 3.92674 | 30.810 | FAIL |
| [51846342841](https://github.com/darunr1/AeroDock/actions/runs/51846342841) | 4/10 | 8/8 | 0.09252 | 3.16843 | 7.54246 | 31.044 | FAIL |
| [51846729789](https://github.com/darunr1/AeroDock/actions/runs/51846729789) | 10/10 | 10/10 | 0.01275 | 0.01631 | 0.03127 | 30.160 | PASS |

The intermediate failed rerun at `7a10d03066a31cb2e72bdd678a1007becfdf13fd` retained clock-loss failures on nominal_00 and nominal_05, plus abort landings on nominal_04, nominal_07, nominal_08 and nominal_09. The other four nominal slots passed. Missing confirmations do not receive estimated errors. Failed runs were re-evaluated too (scorer exit 1) and neither substituted into nor averaged with the latest campaign. The stationary pre-arm readiness check was added between the failed and passing source revisions; the run supports a repeatability improvement but cannot isolate a causal gain or scheduling effect. See [failure analysis](flight-log.md).

## Raw evidence and exact replay

| Run | Durable original paired evaluation archive | SHA-256 |
| --- | --- | --- |
| 51844728820 | [archive](../results/phase2/sitl/attempts/51844728820.zip) | Existing historical archive |
| 51846342841 | [archive](../results/phase2/sitl/attempts/51846342841.zip) | `0b18792d8b5a265a5dda8fa80ec0cb887ec326afd87a8ea132ffea94135214fd` |
| 51846729789 | [archive](../results/phase2/sitl/attempts/51846729789.zip) | `f2f01a464a8567fc1842408e50580ae80f00c321b46190ece0ee0576c28a69c2` |

The paired ZIPs preserve all 30 planned attempt directories, per-batch package inventories, original scores and raw scoring inputs. Full binary PX4 ULogs and MAVLink captures remain in the original per-batch Actions artifacts; they are not included in the compact paired evaluation. Download them before artifact expiration. The [all-slot ledger](../results/phase2/sitl/campaigns/paired-history-trials.csv) and [aggregate history](../results/phase2/sitl/campaigns/paired-history-metrics.csv) retain case identities, timestamps, outcome, duration, evidence availability and metrics across all three campaigns; the raw paths are relative to each ZIP.

From repo root, with the [offline Python environment](../README.md#reproduce-the-experiment), extract each archive into a separate directory. No simulator needs to be running for this replay:

```bash
export PYTHONPATH=ros2_ws/src/padlock
unzip results/phase2/sitl/attempts/51846729789.zip -d /tmp/aerodock-51846729789
python -m padlock.benchmark --sitl /tmp/aerodock-51846729789/paired/feedback /tmp/aerodock-51846729789/paired/baseline --output results/nominal-rescore-51846729789
diff -u /tmp/aerodock-51846729789/evaluation/metrics.csv results/nominal-rescore-51846729789/metrics.csv
```

All three primary and baseline aggregate CSVs reproduced exactly in the local offline environment (the latest scorer exited 0). This replays recorded simulation evidence, not an offline camera model. Subsequent hosted campaigns [52056339344](https://github.com/darunr1/AeroDock/actions/runs/52056339344) and [52056927833](https://github.com/darunr1/AeroDock/actions/runs/52056927833) both failed their full gates. Their feedback nominal results were 9/10 and 8/10 respectively, and fault results were 1/5 and 4/5. The full job artifacts retain their attempts; see the [setup audit](setup-audit.md). The December 25 archive remains historical evidence, not proof of current repeatability. Do not combine different runs.
