# Latency of BLE readings in the runs of 600 s

The latency from the unit to the laptop, `rx_ts - ts`, of every BLE reading in three runs of 600 s, corrected by the mean offset of the laptop clock. Sources: `docs/results/2026-10-26-latency/report.md` (quiet room) and `docs/results/2026-10-27-ble-batches/report.md` (crowded room, before and after batching).

Table: Latency of BLE readings from the unit to the laptop in three runs of 600 s (± 100 ms)

| Run | Quiet room, firmware 0.1.0 | Crowded room, firmware 0.1.1, one message per reading | Crowded room, firmware 0.2.0, batched |
| --- | --: | --: | --: |
| Date | 2026-10-26 | 2026-10-27 | 2026-10-27 |
| Devices heard (hashed addresses) | 34 | 116 | 109 |
| Readings per second | 41.6 | 66.6 | 71.1 |
| Time spent scanning | 95% | 53% | 85% |
| Send windows over the limit | 0 | 75 | 13 |
| Median latency (p50) | 558 ms | 747 ms | 590 ms |
| 95th percentile (p95) | 989 ms | 4,604 ms | 1,025 ms |
| 99th percentile (p99) | 1,029 ms | Not reported | 2,108 ms |
| Maximum | 1,108 ms | 18,081 ms | 3,473 ms |
| Readings over 2 s | 0% | 13.4% | 1.16% |
| Status messages, p95 | 104 ms | 5,495 ms | 169 ms |
