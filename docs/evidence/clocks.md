# The laptop clock against NTP

Every time in the results is a difference between the unit's clock and the laptop's, so both were checked against NTP before they were used. The unit sets its clock by SNTP at start-up; the laptop clock was measured against `pool.ntp.org` at each run, and the offset was applied to every time of that run. Sources: the report of each run in `docs/results/`.

Table: The laptop clock against NTP, and what was done with each offset

| Date | Run | Laptop clock against NTP | Action |
| --- | --- | --- | --- |
| 2026-10-26 | First boot | 1.45 s behind (three samples, 1.449 to 1.470 s) | Latency of this run not reported; laptop synchronised |
| 2026-10-26 | Quiet-room latency run | 16.3 ms behind at the start, 77.0 ms behind at the end | Every latency corrected by the mean, 46.6 ms, and given ± 100 ms |
| 2026-11-17 | Broker beacon | 388 ms behind | Latency of this run not used |
| 2026-11-22 | Calibration day | Unit and laptop up to 0.4 s apart | Replayed response times given ± 0.4 s |
| 2026-12-07 | Live runs R2, R3 and R4 | 246, 297 and 315 ms behind | Applied to every time of each run |
| 2026-12-07 | Live run R5 | 309 ms ahead | Applied to every time of the run |
