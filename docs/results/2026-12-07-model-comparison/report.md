# Near / not near: four algorithms compared

Date: 2026-12-07. Data: the same 24 labelled calibration sessions as [model v2](../2026-11-23-model-v2/report.md), recorded on 2026-11-22: 1,256 windows of 5 s (1 s step) from 4 devices, 220 near (0.5 m) and 1,036 not near (1.0 to 3.5 m). No new recordings.

Files in this folder:

- `compare.py`: makes everything below from `data/raw/` (run from the repo root). It stops if the random forest does not give the confusion matrix of model v2.
- `run_output.md`: everything the script printed.
- `results.csv`: every metric of every algorithm, for both validations, with 95% intervals.
- `predictions.csv`: every window's true band, median RSSI, fold and the prediction of each algorithm (no hashed addresses).
- `folds.csv`: the fold of each session. `config.json`: the seed, the features and each algorithm's settings.
- `errors.csv`: the random forest's errors by device and distance.

## Summary

| Algorithm | Balanced accuracy (95% interval) | F1, near (95% interval) | Precision | Recall | Specificity |
| --- | --: | --: | --: | --: | --: |
| RSSI threshold | 90.8% (77.2% to 99.3%) | 78.0% (33.9% to 96.2%) | 68.6% | 90.5% | 91.2% |
| Logistic regression | 86.5% (73.4% to 97.9%) | 73.7% (29.2% to 93.1%) | 67.3% | 81.4% | 91.6% |
| Decision tree | 67.4% (57.4% to 75.1%) | 48.3% (17.6% to 63.9%) | 58.8% | 40.9% | 93.9% |
| Random forest (in use) | 84.2% (70.4% to 95.4%) | 72.0% (26.8% to 90.9%) | 68.4% | 75.9% | 92.6% |

Unseen sessions, the 5 grouped folds of `ml/train.py`. Near is the positive class.

**On these sessions a single RSSI threshold does better than the random forest in use.** The threshold, chosen on the training folds only, was -71.2 dBm in four folds and -67.8 dBm in one. Compared on the same session draws, its balanced accuracy is 6.6 points higher than the forest's (95% interval +2.1 to +14.5 points; higher in 98% of draws). Logistic regression is 2.3 points higher (-0.1 to +4.1). The single decision tree is far worse. The forest is still the model in `ml/models/` and in the detector: changing the detector is a separate change, to be checked live first.

The result held when a whole device was left out (unseen device): RSSI threshold 91.7% balanced accuracy, logistic regression 88.2%, decision tree 79.6%, random forest 84.5%.

## How it was tested

- **The same folds for every algorithm.** `ml.train.folds`: `GroupKFold(n_splits=5)` over the session name. A session is in exactly one test fold, so no window is tested by a model that saw any window of its session. Neighbouring windows share 4 s of readings, so splitting windows at random would let the model see near-copies of its test rows.
- **Unseen device.** Leave one device out: trained on three devices, tested on every session of the fourth. This is harder than unseen sessions, where the same device is in training at other distances.
- **Training data only.** The threshold, the scaler of logistic regression and every tree are fitted on the training part of each fold. No hyperparameter was tuned: each algorithm has one fixed configuration (`config.json`). The tree and the forest use the forest's limits (depth 8, at least 3 windows per leaf, balanced class weights, seed 0).
- **Features.** The five band features of `ml/features.py`: mean, median, standard deviation, minimum and maximum of the device's RSSI in the window. The threshold uses the median only.
- **Metrics.** Pooled over the out-of-fold predictions of all 1,256 windows. Balanced accuracy = (recall + specificity) / 2; F1 = 2TP / (2TP + FP + FN).

## 95% intervals

The windows are not independent, so the intervals come from a bootstrap over sessions: the 24 sessions are drawn with replacement 2,000 times (seed 0) and the metric is recomputed on the held-out windows of the drawn sessions. For the forest's balanced accuracy:

| Method | 95% interval |
| --- | --: |
| Sessions drawn with replacement; a draw with no near session counted by its specificity alone (the interval quoted until now) | 70.4% to 95.6% |
| Same draws, the 30 of 2,000 draws with no near session left out | 70.4% to 95.4% |
| Stratified: the 4 near and the 20 not-near sessions drawn separately | 73.3% to 93.9% |

The first interval is reproduced, but a draw without a near session cannot measure balanced accuracy, so the second is the one to quote. The intervals are wide because there are only 4 near sessions, one per device, all recorded on one afternoon.

## Device type on an unseen phone

Each phone was held out in turn and the type model (the forest with all features, as in `ml/train.py`) was trained on the other devices. Phone B: 385 of 385 windows called phone. Phone B class: 164 of 164. Phone C class (the Android phone, no manufacturer ID): 318 of 327 (97.2%); 9 were called earpiece. The earpiece cannot be held out the same way, because it is the only earpiece: the model would have no earpiece to learn from. The 100% of model v2 is for unseen sessions of devices the model has seen.

## Errors of the random forest

All 53 missed near windows are at 0.5 m and 69 of the 77 false near windows at 1.0 m, the edge between the bands; the other 8 false near windows are earpiece windows at 2.0 m and 3.0 m. 8 of the 24 sessions have an error.

| Device | Distance (m) | Windows | Median RSSI (dBm) | Missed near | False near |
| --- | --: | --: | --: | --: | --: |
| Earpiece B class | 0.5 | 55 | -64.0 | 29 | 0 |
| Earpiece B class | 1.0 | 55 | -73.5 | 0 | 14 |
| Earpiece B class | 2.0 | 54 | -78.0 | 0 | 7 |
| Earpiece B class | 3.0 | 55 | -77.5 | 0 | 1 |
| Phone B | 0.5 | 55 | -63.5 | 4 | 0 |
| Phone B | 1.0 | 55 | -67.0 | 0 | 55 |
| Phone B class | 0.5 | 55 | -62.0 | 17 | 0 |
| Phone C class | 0.5 | 55 | -65.0 | 3 | 0 |

Median RSSI is the median over the windows of each window's median. The missed near windows had a median of -66.0 dBm (25th to 75th percentile -70.0 to -62.0), the false near windows -67.0 dBm (-68.0 to -64.5): both sit between the near windows called near (median -63.0) and the not-near windows called not near (median -80.0).

What the errors suggest (hypotheses, not tested):

- **The 0.5 m to 1.0 m step is small next to the spread.** In free space, doubling the distance lowers the signal by 20 log10(2) = 6.0 dB, while the earpiece's window RSSI at 0.5 m alone spread from about -71 to -56 dBm ([model v2](../2026-11-23-model-v2/report.md)). Phone B at 1.0 m (-67.0 dBm) was only 3.5 dB below its 0.5 m sessions (-63.5 dBm), so all 55 of its windows were called near.
- **Reflections and the body.** The unit lay on the floor, so the signal arrives directly and by reflection from the floor and nearby people; a small change in position can move a reading by several dB.
- **The forest misses near windows the threshold catches.** All 53 missed near windows have a median RSSI above -71.2 dBm, so a cut at -71.2 dBm, the threshold of four of the five folds, calls them near. A likely reason is that the forest also splits on the spread, minimum and maximum of the RSSI, which differ from device to device; with only 4 near sessions it may learn details of those sessions that do not carry over. A single cut on the median cannot do that.

## Limitations

- 24 sessions, 4 devices, one afternoon, two rooms. Only 4 sessions are near, so every near result rests on 4 recordings.
- The threshold depends on how strongly a device transmits. A device that transmits more weakly than the four tested (the Android phone advertised from an app at +1 dBm) would need a different threshold.
- The comparison is on recorded sessions, not live: the detector still uses the forest.
