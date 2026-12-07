# Errors of the near / not-near random forest

Errors on held-out sessions (5 groups of sessions), by device and distance. Only 8 of the 24 sessions had any error: all 53 missed near windows were at 0.5 m, and 69 of the 77 false near windows at 1.0 m. Source: `docs/results/2026-12-07-model-comparison/errors.csv`, made by `compare.py`.

Table: Errors of the random forest on held-out sessions, by device and distance; RSSI is the median of the window medians

| Device | Distance (m) | Windows | RSSI (dBm) | Missed near | False near |
| --- | --: | --: | --: | --: | --: |
| Earpiece | 0.5 | 55 | -64.0 | 29 | 0 |
| Earpiece | 1.0 | 55 | -73.5 | 0 | 14 |
| Earpiece | 2.0 | 54 | -78.0 | 0 | 7 |
| Earpiece | 3.0 | 55 | -77.5 | 0 | 1 |
| Phone B | 0.5 | 55 | -63.5 | 4 | 0 |
| Phone B | 1.0 | 55 | -67.0 | 0 | 55 |
| Phone B class | 0.5 | 55 | -62.0 | 17 | 0 |
| Phone C class | 0.5 | 55 | -65.0 | 3 | 0 |
