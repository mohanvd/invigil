# Traceability and reproduction

Each design requirement is traced to its test, its data and the script that computes it. The raw sessions (`data/raw/`) stay on the team's laptop, because they hold the hashed addresses of other people's devices; the summaries, the held-out predictions and the scripts are in this repository.

Table: Traceability of each design requirement. Folders are in `docs/results/`: live = `2026-12-07-live-tests`, v2 = `2026-11-23-model-v2`, comparison = `2026-12-07-model-comparison`; the live tests are run by `invigil/livetest.py`

| DR | Test | Data and script | Result and sample size |
| --- | --- | --- | --- |
| DR1 | Test 7; replay in Test 3 | live: `response.csv`, runs R2 and R5 | Median 1.25 s; 20 of 20 within 5 s |
| DR2 | Tests 1 and 2 | 24 sessions on the laptop; v2: `confusion_type.csv`, `make_checks.py` | 100% of 1,256 windows; 4 devices, 2 types |
| DR3 | Tests 1 and 2 | Same sessions; comparison: `predictions.csv`, `compare.py` | 84.2% balanced (70.4% to 95.4%); 4 near sessions |
| DR4 | Test 7; 600 s runs in Test 4 | live: `response.csv` (R5), `detection-latency.csv` (R2) | p95 0.53 s to the screen; 10 of 10 |
| DR5 | Test 7; baseline in Test 5 | live: `falsealarm.csv`, run R4 | 0 alerts in 60 min, one room |
| DR6 | Test 7; calibration in Test 6 | live: `range.csv`; `2026-11-22-calibration/summary.csv` | 10 of 10 at 3.0 m and 3.5 m, one phone |

Missing evidence: the false-alarm result has no figure; the smartwatch has no complete session; the live tests used one phone; and the raw sessions can be checked only on the team's laptop.

## To reproduce the results

1. Clone github.com/mohanvd/invigil and install Python 3.11 or newer with `pip install -r requirements.txt`.
2. Copy the raw sessions from the team's laptop into `data/raw/`.
3. Run `python docs/results/2026-11-23-model-v2/make_checks.py` for DR2 and DR3; it writes the confusion matrices.
4. Run `python docs/results/2026-12-07-model-comparison/compare.py` for the metrics, the intervals, the comparison and the errors; it stops if the forest does not give the confusion matrix of step 3.
5. For the live tests, start the system with `python -m invigil start`, then run `python -m invigil test response`, `range` and `falsealarm`; each run writes its results and a report to `docs/results/`.
