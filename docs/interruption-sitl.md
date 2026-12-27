# SITL interruption and fallback validation

**Scored interruption gate: PASS in the archived full campaign.** Run [51846729789](https://github.com/darunr1/AeroDock/actions/runs/51846729789) at [64018c835fa671607f9fb15ae6eb08bb0f7bdc76](https://github.com/darunr1/AeroDock/commit/64018c835fa671607f9fb15ae6eb08bb0f7bdc76) on 2026-12-25 UTC is the same campaign as the nominal publication. The existing scorer was rerun against its exact archived truth, outcome and tick logs. The observed environment was Ubuntu 24.04, ROS Jazzy, Gazebo Harmonic 8.16.0 (software profile), PX4 v1.16.0 and pinned DDS Agent v2.4.3; full revisions are in every attempt.json.

The five primary cases are planned perception-interface interruptions, not real occlusion or network packet-loss tests. A touchdown confirmation requires actual AUTO_LAND, a fresh landed detector sample after the land request and subsequent disarm. An abort with confirmed fallback touchdown is still an **abort**, not a landing success.

## All five scored interruptions

| Scenario | Injection (sim s) | Injected ticks / zero down | Recovery or timeout (sim s) | Terminal outcome | AUTO_LAND / confirmed / disarmed (sim s) | Matched error (m) |
| --- | --- | ---: | --- | --- | --- | ---: |
| align_short | 13.364–13.676 | 7 / 7 | Reacquired 13.728 | COMPLETE | 26.000 / 28.132 / 30.160 | 0.00979 |
| align_long | 13.028–14.016 | 20 / 20 | Reacquired 14.068 | COMPLETE | 26.340 / 28.576 / 30.604 | 0.00525 |
| descent_short | 18.304–18.512 | 5 / 5 | Reacquired 18.564 | COMPLETE | 27.092 / 29.276 / 31.304 | 0.00504 |
| descent_long | 16.848–18.304 | 29 / 29 | Reacquired 18.356 | COMPLETE | 26.780 / 29.016 / 30.992 | 0.00698 |
| descent_timeout | 19.268–22.232 | 58 / 58 | ABORT 21.296 | ABORT | 21.348 / 27.276 / 29.304 | 0.09067 |

All five entered RECOVER during injection. Four reacquired valid guidance and finished COMPLETE within the 0.25 m threshold. The three-second loss began at 19.268 s and timed out at 21.296 s (2.028 simulated seconds after injection began, beyond the two-second recovery budget), then PX4 entered AUTO_LAND, confirmed touchdown and disarmed. Its fallback error of 0.09067 m is measurable but excluded from successful landings. All five passed their distinct checks.

| Controller | Interruption checks | Successful guided landings | Confirmed touchdowns | Invalid positive-down ticks / invalid guided ticks | Total guided ticks |
| --- | ---: | ---: | ---: | ---: | ---: |
| Primary feedback | 5/5 | 4/5 | 5/5 | 0/104 | 1,158 |
| Reduced-gain baseline | 5/5 | 4/5 | 5/5 | 0/117 | 1,164 |

Across the primary nominal **and** interruption groups, the campaign recorded **0 invalid-guidance positive-down commands among 112 invalid guided ticks (3,530 guided ticks total)**. The baseline independently recorded 0/120 invalid ticks out of 3,383 total guided ticks. All 119 primary injected ticks had exactly zero requested descent. Terminal PX4 landing after handoff is not a guided command. The [slot ledger](../results/phase2/sitl/campaigns/51846729789-interruption-slots.csv) includes both controllers, every attempt start UTC, source revision, actual injection, reacquisition or abort, matched truth and terminal times.

## Additional diagnostics (not scored)

These were separate attempts in the **same workflow run and revision**. Their results do not change the 5-case fault or 15-case combined denominator.

| Case | Direct evidence observed in log | Outcome |
| --- | --- | --- |
| Stationary fixture | 30/30 frames within fixture tolerance | PASS, calibration only |
| nominal_01 recording | COMPLETE, confirmation and disarm | 0.00415 m |
| descent_long recording | 29/29 injected ticks at zero descent | COMPLETE, 0.01809 m |
| Stale observation | Four actual corrupted observations aged 1.068–1.076 s (fifth injection tick had no observation); 4/4 rejected, 5/5 zero descent | COMPLETE, 0.00488 m |
| Wrong ID | All five actual observations had ID 1; 5/5 rejected and zero descent | COMPLETE, 0.01629 m |
| Nonfinite depth | All five actual depth estimates NaN; 5/5 rejected and zero descent | COMPLETE, 0.01407 m |
| DDS agent killed during ALIGN | Cut after tick at 13.520 s; ABORT and heartbeat cessation at 13.728 s | PX4 console recorded failsafe, landing detected and disarmed by landing; ROS did **not** confirm touchdown and no error is credited |
| Camera bridge absent before arm | No archived attempt of this diagnostic in the campaign | Not in December 25 campaign; separately passed on December 27 (see below) |

The first hosted PR diagnostic job [52056927833 / 160960812071](https://github.com/darunr1/AeroDock/actions/runs/52056927833/job/160960812071) passed the missing-camera case: both image and intrinsics missing, no camera sizes received, and `armed_seen=False`. The full paired campaign nevertheless failed (feedback 8/10 nominal, 4/5 interruptions; baseline 9/10 nominal, 3/5 interruptions). Zero invalid positive-down commands were scored. The failed slots and artifacts are retained; this diagnostic does not convert the overall campaign to PASS. The setup mitigation is described in the [setup audit](setup-audit.md).

The new bridge diagnostic starts the same isolated simulation while intentionally omitting the camera bridge and never starting a mission; after the readiness window it requires current PX4 status and position, both camera streams missing, no camera receipt and no observed armed status. It writes streams.log and bridge.json. If any other stream is unhealthy or any camera/armed sample is observed, it fails. The expected negative check cannot be used as nominal permission to arm. Run from the sourced SITL shell:

```bash
python3 scripts/sitl.py nominal_00 --fault bridge --headless
```

Use the software-rendering and Xvfb flags in the [runbook](sitl.md) on hosted systems. The change includes a pure unit regression and the hosted workflow invokes the new case only in its separate diagnostic job. The negative case is not included in recorded() or the scored suite.

## Raw records, prior failures and replay

- [Full original paired archive at nominal publication commit](https://github.com/darunr1/AeroDock/blob/d7b4ae5de0ddcfaf17f8f5629541834d350413c6/results/phase2/sitl/attempts/51846729789.zip): all 30 attempts, raw per-tick data, independent truth, original metrics and flight events. SHA-256 `f2f01a464a8567fc1842408e50580ae80f00c321b46190ece0ee0576c28a69c2`.
- [Compact diagnostic archive](../results/phase2/sitl/attempts/51846729789-diagnostics.zip): all diagnostic attempt metadata, raw text logs, calibration tables, ticks and truth CSVs, outcomes/assessments, fixture and environment data. SHA-256 `1b4ce4c5e384119426969c0b8dffd075905b2a45cd97dfa0b533c2f3b37dbcc8`. Generated frames, video and binary flight captures remain in the [original workflow diagnostic artifact](https://github.com/darunr1/AeroDock/actions/runs/51846729789/artifacts/17872976844) (SHA-256 `a45633ccdbb7593777a507e3648cb7e06fa9437636c19b86cf34ff7ce8cba017`); download before expiration.
- [Diagnostic ledger](../results/phase2/sitl/campaigns/51846729789-diagnostics.csv) preserves case IDs, actual UTC attempts, evidence and raw ZIP paths.
- [Earlier campaign 51844728820](../results/phase2/sitl/attempts/51844728820.zip) passed 5/5 interruptions for each controller but failed the primary nominal gate. [Intermediate campaign 51846342841](https://github.com/darunr1/AeroDock/blob/d7b4ae5de0ddcfaf17f8f5629541834d350413c6/results/phase2/sitl/attempts/51846342841.zip) passed 5/5 primary and only 2/5 baseline interruptions; its failed slots and nominal failures remain visible. [Prior diagnostics](flight-log.md#separate-negative-tests) remain separately archived. None substitutes for a scored slot.

To rescore, extract the paired archive into a fresh directory and use the existing offline benchmark as described in [validation protocol](validation.md). Rescoring yields the same primary and baseline metrics as the hosted campaign. Verify the terminal events from the raw ticks and detector stamps, and compare truth within 100 ms. No hardware or real flight conclusions are claimed.

The second PR #5 full run [52133900370](https://github.com/darunr1/AeroDock/actions/runs/52133900370) retained all planned attempts and failed the paired evaluator; feedback passed 5/10 nominal and 5/5 interruptions, reduced-gain baseline passed 3/10 nominal and 5/5 interruptions. The separate diagnostics passed, including the missing-camera bridge case. See [setup audit](setup-audit.md#second-full-campaign-failure-and-follow-up) for the paired run comparison and next mitigation. The no-camera diagnostic retains its original subscription queue and full wait so the absence of camera receipts and of any armed status remain independently checked. No scored cases are excluded or replaced.


The third PR #5 full run [52177133040](https://github.com/darunr1/AeroDock/actions/runs/52177133040) passed the paired evaluator (10/10 feedback nominal, 5/5 feedback interruptions, 6/10 baseline nominal, 5/5 baseline interruptions), but the complete workflow **failed** because baseline batches 1 and 2 failed. All 30 results remain in the [retained run ledger](../results/phase2/sitl/campaigns/52177133040-trials.csv); the [setup audit](setup-audit.md#third-full-campaign-failure-and-launch-scheduling-follow-up) records the remaining clock, scheduler and late-start problems. The new concurrent startup sequence is used only for normal flight attempts. The missing-camera negative diagnostic still starts after model/pad creation, runs the original full observation window and additionally checks that no camera process, mission process or launch-release record exists.
