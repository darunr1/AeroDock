# Gazebo frame regression

[Replay tests](../ros2_ws/src/padlock/test/test_calibration.py) · [Calibration history](calibration.md) · [Two-version replay](https://github.com/darunr1/AeroDock/actions/runs/52380380633)

The regression references **13 existing simulator images**. The first
three are negative controls, nine have known geometry and one exercises
a small airborne tag. These deliberately selected examples cannot
measure detection probability or estimate landing accuracy.

## Fixture index and results

Each stationary group uses `fixture0.png`, `fixture1.png` and
`fixture2.png` from its linked directory. Each is the first grayscale
frame saved at that viewpoint by the [Gazebo fixture](../simulation/calibrate.py).
The adjacent `attempt.json` records the capture revision and simulator.
Read the matching row of `calibration.csv` for the camera matrix.
The detector used at capture time sometimes failed, so the replay checks
the known rig geometry independently of the old detector output.

| Capture | Sensor | Expected replay | Max horizontal residual | Max absolute depth residual |
|---|---|---|---:|---:|
| [51836677998](../results/phase2/calibration/51836677998) | 1280 × 960 | Reject all three empty views | n/a | n/a |
| [51841558473](../results/phase2/calibration/51841558473) | 1280 × 960 | ID 0 at each pose | 4.21 mm | 23.74 mm |
| [51843723339](../results/phase2/calibration/51843723339) | 640 × 480 | ID 0 at each pose | 6.26 mm | 40.88 mm |
| [51844728820](../results/phase2/calibration/51844728820) | 640 × 480 | ID 0 at each pose | 6.26 mm | 40.88 mm |

North, east and depth in metres for indices 0, 1 and 2 are (0, 0, 2),
(0.35, −0.50, 3) and (−0.40, 0.25, 2.5). Use the east-facing rig
quaternion with zero lever arm. The horizontal residual is the Euclidean
error in north and east. Each positive view must stay within 0.05 m
horizontally and 0.15 m in depth. No residual is assigned to an empty view.
The final run had incomplete stream delivery. Only its saved frames are
under test here. The 51842364176 PNGs duplicate 51841558473 byte for byte
and are excluded.

[Airborne frame 287](../results/phase2/calibration/51843723339/airborne.jpg)
came from the `descent_long` recording. Remove the 80-row overlay,
keep the original 640 × 480 calibration, and use a level attitude
and the default mount offset for a scale check. Both builds decoded
ID 0 at 2.379 m. The test requires 2–3 m, with no synchronized pose
available for a residual.

## Repeat the checks

After the [offline setup](../README.md), run from the checkout root.

```bash
python -m pytest -q -s ros2_ws/src/padlock/test/test_calibration.py
```

OpenCV 4.10.0 (headless 4.10.0.84) and 4.6.0 (contrib headless 4.6.0.66)
on Ubuntu 24.04 with Python 3.12 and NumPy 1.26.4 agreed on all 13
examples to the displayed precision. CI runs the older API in a separate
job so only one OpenCV wheel is installed in each environment.

The natural airborne replay allows a direct decode. A separate test forces
only the native miss and runs the real detector on a 2× bilinear enlargement.
The pose must retain its source scale. Controlled detector outputs also
check that wrong or ambiguous IDs cannot trigger a second decode, that
the retry preserves the 12-source-pixel minimum and that a persistent miss
gets one retry at 640 px and none at 1280 px. These branch tests add no
new examples to the table.
