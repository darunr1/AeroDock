# Demonstration and interview guide

**[Play the 69-second demo](media/aerodock-demo.mp4?raw=true)** or open `docs/media/aerodock-demo.mp4` after cloning. The two full-length source videos are hosted in this repository. If your browser downloads the MP4, play the saved file.

| Demo time | What to check |
|---|---|
| 0:00–0:04 | A crop of the nominal camera recording introduces the question. What happens when the supervisor stops receiving a valid tag? |
| 0:04–0:28 | Watch the first approach. Brief losses interrupt alignment. The controller hands off to PX4 and waits for contact evidence. |
| 0:28–0:34 | Compare the nominal landing confirmation at 29.952 s with disarm at 31.980 s. |
| 0:34–0:44.6 | The second run starts from a different offset. An injected 1.5 s loss begins at 18.044 s of mission time. |
| 0:44.6–0:47.6 | The edit holds one recorded frame for three seconds. The tag remains visible because the injector masks observations after detection. |
| 0:47.6–1:01 | Guidance returns at 19.552 s. After a fresh alignment dwell the supervisor resumes descent at 20.072 s. |
| 1:01–1:09 | The second log confirms landing at 30.160 s and disarm at 32.136 s. All 29 masked ticks had a zero down request. |

## Source recordings

Both excerpts use seconds 8–32 of the source videos at normal speed, sampled at 25 fps with repeated frames. The embedded clock shows simulation time. Camera images come from Gazebo. The original PadLock labels, state, velocity and north-up track were added after recording. The edit adds run IDs, explanations, a labeled pause and result cards. The 25 cm ring is the scoring radius. Error uses the independent Gazebo pose at the first confirmed landed tick. The log can continue after the last camera frame.

| Video | What to watch | Source |
|---|---|---|
| [Nominal landing](../results/phase2/sitl/nominal_01.mp4?raw=true) | Tag acquisition at 13.68 s, first descent at 18.36 s, AUTO_LAND at 27.77 s, landed at 29.95 s, disarmed at 31.98 s. Horizontal error 1.54 cm. | [Run 51843723339](https://github.com/darunr1/AeroDock/actions/runs/51843723339), 7f1cba3, 20:32:40 UTC, [logs](../results/phase2/sitl/attempts/51843723339.zip) |
| [Recovery from a 1.5 s dropout](../results/phase2/sitl/descent_long.mp4?raw=true) | At 18.04 s, the visible tag is masked from guidance. Watch the down request go to zero, then renewed alignment. AUTO_LAND at 27.98 s, landed at 30.16 s, disarmed at 32.14 s. Horizontal error 1.43 cm. | [Run 51845597550](https://github.com/darunr1/AeroDock/actions/runs/51845597550), cb6e723, 20:49:35 UTC, [logs](../results/phase2/sitl/attempts/51845597550.zip) |

Use the [local viewer](viewer.md) to check the recorded phases and the [trial scorer](../ros2_ws/src/padlock/padlock/benchmark.py) to verify the error. Each archive stores the camera index, ticks, ground truth, outcome and assessment. The two source directories are `20261225T203240.273407Z/nominal_01` and `20261225T204935.627418Z/descent_long` respectively.

## Limits

These are separate validation flights on 2026-12-25, outside the scored suites. The first run subsequently failed its recovery step. Its nominal clip contains momentary detection losses before the small-tag retry was introduced. Both videos predate the extra level-and-stationary ground check. They show a sampled onboard feed at simulation timestamps, with state overlays generated after flight. The aircraft-shaped silhouette on the ground is a shadow. The supervisor receives no Gazebo position.

These diagnostics do not establish a success rate. Use the [complete 30-slot paired campaign](nominal-sitl.md) for that comparison. Observation masking tests the supervisor response. It cannot establish detector performance under physical occlusion, real braking distance, wind tolerance or aircraft readiness.

## Rebuild the edit

On Linux with FFmpeg and ffprobe (verified with 7.1.6), libx264, drawtext and DejaVu Sans installed, choose a new output path.

```sh
python scripts/build_demo.py results/review-demo.mp4
```

The [edit script](../scripts/build_demo.py) checks source digests, run revisions, frame-to-tick matching, recorded outcomes and the injected interval. It reads card values from the logs. The [regression tests](../ros2_ws/src/padlock/test/test_demo.py) re-score both trials, check the movie duration and compare the preview and paused camera view with their sources. The compact archives omit raw JPEG sequences. Rebuilding this edit uses the already encoded clips.

## Record real evidence

For an onboard recording, install FFmpeg on Ubuntu with `sudo apt install ffmpeg`. From `~/AeroDock` in a sourced simulation shell, run `python3 scripts/sitl.py nominal_01 --record` and `python3 scripts/sitl.py descent_long --record` separately after calibration. Use `python3 scripts/encode.py results/sitl/<UTC>/nominal_01` or the corresponding descent_long directory. The optional recorder saves received camera views with tick status below the image, a frames.csv time index and a variable-frame-rate MP4 when encoded. Observe the onboard scene even when the injector hides observations from the supervisor. Recording carries extra CPU cost and is disabled for benchmarks. Check assessment.json and the last frame before presenting a clip. Use the desktop method below for another perspective.

To recreate the telemetry overlay from a trial that contains frames, run `python3 scripts/demo.py results/sitl/<UTC>/nominal_01 results/review.mp4` with a fresh output filename. GitHub Actions stores the original JPEG sequences in its time-limited artifacts. The checked-in ZIPs preserve the frame indices and logs. The MP4s are already encoded.

1. For an external view, use an isolated Linux desktop with functioning Gazebo rendering. Complete [M1 and M2](validation.md) using the [SITL runbook](sitl.md) first. In the same sourced terminal, run `python3 scripts/sitl.py nominal_01` without the headless flag. Start recording **before** launch so the entire sequence is available. Use the desktop screen recorder or OBS with desktop capture at 1080p/30 fps. Keep the Gazebo view, UTC run directory and terminal visible. Use a second terminal in the repository for `tail -F results/sitl/<UTC>/nominal_01/mission.log`. Substitute the printed directory.
2. Repeat with `python3 scripts/sitl.py descent_long`. Capture the 1.5 s interruption, transition to RECOVER, renewed alignment and final outcome. Record a failure as a failure. Never replace missing footage with a rendered trajectory.
3. Keep each uncut recording beside its raw attempt. Check the matching ticks.csv for Offboard, request, AUTO_LAND, confirmed and disarmed transitions. Compare the terminal trajectory with truth.csv. Confirm no positive guided down command on invalid ticks. For the quantitative summary, use the complete scored suite and disclose if the recording is a separate run.
4. Only after reviewing the clips, attach them to a GitHub release or PR and link them from the README with commit, scenario and UTC identifiers. Keep large videos out of Git. Remove personal notifications and unrelated windows before sharing.

## Five-minute walkthrough

| Time | What to show and say |
|---|---|
| 0:00–0:30 | Open the [architecture](architecture.md). Trace camera → pose → supervisor → PX4. Follow the separate Gazebo pose path to scoring. Only the evaluator sees the vehicle's world position. |
| 0:30–1:39 | Play the [demo](media/aerodock-demo.mp4?raw=true) without skipping the pause. Point out the difference between a visible tag and a valid observation, then compare AUTO_LAND, confirmation and disarm. |
| 1:39–2:30 | Open the [viewer](viewer.md) on diagnostic 51845597550. Step one tick back from **Interruption**. The requested down speed changes from 0.30 to 0.00 m/s. Select **Reacquired** and show why the 0.50 s dwell restarts. |
| 2:30–3:15 | Choose scored run 51846729789 and `feedback / descent_timeout`. The three-second loss exceeds the two-second recovery budget. The supervisor aborts, PX4 completes a fallback landing and the check passes. This contributes to four successful landings across five interruption checks. |
| 3:15–4:10 | Open the [scored comparison](nominal-sitl.md). Count the ten nominal attempts per controller. Explain why median horizontal error includes all measurable confirmed touchdowns and show the earlier 6/10 and 4/10 primary results. |
| 4:10–5:00 | Show [one failed preflight estimate](flight-log.md#first-paired-campaign). Discuss the observed drift, the later readiness gate and the need for repeated runs under different host loads. End with the limits of a fixed pad and simulated camera. |

## Interview questions to rehearse

* **Why proportional control?** Explain how saturation bounds the horizontal speed vector even on diagonal approaches. Discuss noise, delay and what a higher gain could do on a real velocity loop.
* **Why use camera calibration?** Relate K, the known black square size and corner order to pose recovery. Explain how a sign error or unmodeled tilt can look like a lateral offset. Use the centered-tag solver regression as a concrete debugging example.
* **How is freshness measured?** Identify the timestamp domains, the stale threshold, receipt watchdogs and why an advancing clock matters. A cached valid frame cannot sustain alignment dwell by itself.
* **What does fail-safe mean here?** The supervisor stops guided descent. The adapter requests terminal mode or stops the heartbeat on communication loss. PX4 owns braking and contact detection. Verify that behavior independently.
* **How strong is the comparison?** It isolates gain on a small deterministic set. It cannot predict performance under wind, low texture, vibration, occlusion or scheduling jitter.

## Evidence-backed résumé wording

Use only after personally reproducing and understanding the work.

* Integrated a ROS 2 Jazzy AprilTag supervisor with PX4 SITL and Gazebo Harmonic, verifying autonomous takeoff, alignment, descent, AUTO_LAND, touchdown and disarm from recorded telemetry.
* Tested missing, stale, invalid and wrong-ID observations in simulation and verified PX4's fallback landing after interrupting the DDS agent.

Only quote accuracy alongside the campaign ID, success count, touchdown count and simulation conditions. Omit flight hours, aircraft deployment and hardware claims.
