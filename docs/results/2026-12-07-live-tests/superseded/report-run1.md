# Live tests: 2026-12-07

Files: `response.csv`.

## Response time and alert latency (DR1, DR4)

Trials: 10. Alert within the timeout: 10 of 10.

| Time | Trials | Median | p95 | Max | Met target |
| --- | --- | --- | --- | --- | --- |
| Response: switch on to alert (DR1) | 10 | 1.41 s | 2.15 s | 2.29 s | 10 of 10 (at most 5 s) |
| Transport: first reading, unit to laptop | 10 | 1.17 s | 1.88 s | 2.18 s |  |
| Detector: laptop receive to detection published | 10 | 0.11 s | 1.11 s | 1.11 s |  |
| Dashboard: detection published to on screen | 0 | | | |  |
| Alert latency: unit to on screen (DR4) | 0 | | | | 0 of 0 (within 2 s) |
| Clear: switch off to alert cleared | 10 | 4.66 s | 5.17 s | 5.19 s |  |

DR1: pass. DR4: pending.
