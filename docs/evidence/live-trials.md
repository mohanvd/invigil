# Live trials of 2026-12-07

Every live trial, from `docs/results/2026-12-07-live-tests/` (`response.csv`, `range.csv`). In run R2 the time was taken to the detection at the laptop, so no latency to the screen was timed; in run R5 it was taken to the alert drawn on the screen. All times are ± 0.4 s.

Table: The 20 live response trials, phone at 0.5 m (times in seconds, ± 0.4 s)

| Run | Trial | Response time | Unit to laptop | Detector | Latency to the screen | Type | Band | RSSI (dBm) |
| :-: | :-: | --: | --: | --: | --: | --- | --- | --: |
| R2 | 1 | 1.43 | 0.32 | 1.11 | Not timed | phone | near | -67 |
| R2 | 2 | 0.69 | 0.57 | 0.11 | Not timed | phone | near | -67 |
| R2 | 3 | 1.32 | 1.15 | 0.17 | Not timed | phone | not near | -70 |
| R2 | 4 | 2.29 | 2.18 | 0.11 | Not timed | phone | not near | -66 |
| R2 | 5 | 0.56 | 0.45 | 0.11 | Not timed | phone | near | -54 |
| R2 | 6 | 1.47 | 1.36 | 0.11 | Not timed | phone | near | -61 |
| R2 | 7 | 1.63 | 1.52 | 0.11 | Not timed | phone | near | -70 |
| R2 | 8 | 1.99 | 0.87 | 1.11 | Not timed | phone | not near | -72 |
| R2 | 9 | 1.30 | 1.19 | 0.11 | Not timed | phone | not near | -71 |
| R2 | 10 | 1.39 | 1.27 | 0.11 | Not timed | phone | not near | -76 |
| R5 | 1 | 1.26 | 0.71 | 0.27 | 0.65 | phone | near | -62 |
| R5 | 2 | 2.01 | 1.74 | 0.23 | 0.33 | phone | near | -54 |
| R5 | 3 | 1.18 | 0.92 | 0.11 | 0.33 | phone | near | -56 |
| R5 | 4 | 0.95 | 0.68 | 0.11 | 0.34 | phone | near | -57 |
| R5 | 5 | 0.68 | 0.42 | 0.12 | 0.32 | phone | near | -56 |
| R5 | 6 | 1.18 | 0.92 | 0.11 | 0.33 | phone | near | -60 |
| R5 | 7 | 1.23 | 0.95 | 0.11 | 0.39 | phone | near | -58 |
| R5 | 8 | 1.18 | 0.92 | 0.11 | 0.33 | phone | near | -58 |
| R5 | 9 | 0.91 | 0.63 | 0.11 | 0.29 | phone | near | -60 |
| R5 | 10 | 0.70 | 0.42 | 0.11 | 0.33 | phone | near | -46 |

Table: The 20 live range tries, 10 s each (median RSSI in dBm)

| Try | 3.0 m: detected | 3.0 m: median RSSI | 3.0 m: band | 3.5 m: detected | 3.5 m: median RSSI | 3.5 m: band |
| :-: | :-: | --: | --- | :-: | --: | --- |
| 1 | Yes | -71 | not near | Yes | -70 | near |
| 2 | Yes | -66 | near | Yes | -70 | not near |
| 3 | Yes | -70 | not near | Yes | -63 | not near |
| 4 | Yes | -71 | not near | Yes | -71 | near |
| 5 | Yes | -68 | not near | Yes | -69 | not near |
| 6 | Yes | -71 | not near | Yes | -68 | not near |
| 7 | Yes | -69.5 | not near | Yes | -70 | not near |
| 8 | Yes | -69.5 | not near | Yes | -69 | near |
| 9 | Yes | -70 | not near | Yes | -70 | not near |
| 10 | Yes | -68 | not near | Yes | -74 | not near |

In the 60-minute false-alarm run (R4), 0 alerts were raised, 95 BLE readings were heard from 5 devices, and the unit was never offline (`falsealarm.csv`).
