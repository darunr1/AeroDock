# Inspect recorded trials

From a checkout with Python 3.12, run one command at the repository root.

```sh
python scripts/view_results.py
```

The standard library builds `results/viewer.html` and opens it in your browser. On a headless machine add `--no-open`, then open the file alongside the unchanged `phase2` directory. JavaScript runs locally. No server, ROS installation, simulator or network connection is required. Rerun the command to refresh the snapshot.

![AeroDock at the start of the recorded 1.5 s interruption](media/evidence-viewer.png)

## Three cases to inspect

1. **Diagnostic 51845597550** opens at 18.044 s in `descent_long`. The supervisor entered RECOVER and requested 0.00 m/s down. Click **Reacquired** to see ALIGN at 19.552 s. Use **Recording** to compare the [camera view](../results/phase2/sitl/descent_long.mp4?raw=true) with those ticks.
2. **Scored SITL 51846729789** has 15 cases for each controller. Choose `feedback / descent_timeout` and **Final tick**. The mission aborted and the fallback check passed. A measured touchdown can coexist with an unsuccessful mission.
3. **Scored SITL 51844728820** includes the failed `feedback / nominal_05`. Its trace stops early. A dash means that a measurement is unavailable.

Click the timeline or move the slider with the arrow keys. The cursor shows one saved tick at a time. North and east are vehicle coordinates relative to the pad. The dashed ring is the 0.25 m scoring radius. The down trace shows requested velocity, with positive values downward. Only ticks marked as guided and carrying a known validity flag enter the displayed valid / guided count.

## Evidence sources

The [paired ledger](../results/phase2/sitl/campaigns/paired-history-trials.csv) supplies the saved assessments for three SITL runs. **Source ZIP** opens the corresponding [archive](../results/phase2/sitl/attempts). The viewer uses the scorer's nearest Gazebo pose within 100 ms and the pad offset from each attempt. The [offline comparison](../results/phase2/offline/trials.csv) supplies separate model coordinates from [saved ticks](../results/phase2/offline/ticks.zip).

The two [filmed diagnostics](demo.md) use their own assessment JSON and exact archive paths. The viewer checks the revision, scenario and movie digest before linking a recording. Scored trials have no camera link even when their names match. Missing files, incomplete records and timestamp gaps are flagged. Saved outcomes remain separate from the available traces. The viewer never reruns a simulation or changes a score.
