# Live tests: 2026-12-07

| Run | Test | Started | Firmware | Laptop clock vs NTP | Min RSSI | Whitelisted |
| --- | --- | --- | --- | --- | --- | --- |
| R2 | response | 2026-12-07 01:22 (approx.) | 0.3.0 | +246 ms | -85 dBm | 1 |
| R3 | range: phone | 2026-12-07 02:07:14 | 0.3.0 | +297 ms | -85 dBm | 1 |
| R4 | falsealarm | 2026-12-07 02:20:38 | 0.3.0 | +315 ms | -85 dBm | 2 |

Files: `runs.csv`, `response.csv`, `range.csv`, `falsealarm.csv`.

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

## Detection range (DR6)

| Distance | Trials | Detected | Rate | Median RSSI | Called near |
| --- | --- | --- | --- | --- | --- |
| 3 m | 10 | 10 | 100% | -70 dBm | 1 of 10 |
| 3.5 m | 10 | 10 | 100% | -70 dBm | 3 of 10 |

Farthest distance detected in at least 90% of trials: 3.5 m. DR6 (at least 3 m): pass.

## False alarms (DR5)

| Run | Started | Minutes | Alerts | Per hour | BLE readings | Devices heard | Unit offline | Stopped early |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| R4 | 2026-12-07 02:22:09 | 60.0 | 0 | 0.00 | 95 | 5 | 0 s | no |
| All | | 60.0 | 0 | 0.00 | | | | |

DR5 (at most 1 per hour, over at least 60 minutes): pass.
