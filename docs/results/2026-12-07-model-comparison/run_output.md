# Model comparison, run output

scikit-learn 1.9.1, numpy 2.5.3, pandas 3.0.6
1256 windows (5 s, 1 s step) from 24 sessions of 4 devices; near (0.5 m) 220, not near 1036

## Near / not near, unseen sessions (5 grouped folds)

| Algorithm | Balanced accuracy | F1 (near) | Precision | Recall | Specificity | TP | FN | FP | TN |
| --- | --: | --: | --: | --: | --: | --: | --: | --: | --: |
| RSSI threshold | 90.8% (77.2% to 99.3%) | 78.0% (33.9% to 96.2%) | 68.6% | 90.5% | 91.2% | 199 | 21 | 91 | 945 |
| Logistic regression | 86.5% (73.4% to 97.9%) | 73.7% (29.2% to 93.1%) | 67.3% | 81.4% | 91.6% | 179 | 41 | 87 | 949 |
| Decision tree | 67.4% (57.4% to 75.1%) | 48.3% (17.6% to 63.9%) | 58.8% | 40.9% | 93.9% | 90 | 130 | 63 | 973 |
| Random forest (in use) | 84.2% (70.4% to 95.4%) | 72.0% (26.8% to 90.9%) | 68.4% | 75.9% | 92.6% | 167 | 53 | 77 | 959 |

## Near / not near, unseen device (leave one device out)

| Algorithm | Balanced accuracy | F1 (near) | Precision | Recall | Specificity | TP | FN | FP | TN |
| --- | --: | --: | --: | --: | --: | --: | --: | --: | --: |
| RSSI threshold | 91.7% (77.9% to 99.6%) | 80.7% (36.0% to 97.6%) | 72.9% | 90.5% | 92.9% | 199 | 21 | 74 | 962 |
| Logistic regression | 88.2% (76.8% to 98.9%) | 77.4% (34.4% to 95.7%) | 72.3% | 83.2% | 93.2% | 183 | 37 | 70 | 966 |
| Decision tree | 79.6% (68.6% to 94.0%) | 69.9% (35.1% to 87.6%) | 78.9% | 62.7% | 96.4% | 138 | 82 | 37 | 999 |
| Random forest (in use) | 84.5% (72.3% to 95.2%) | 73.7% (29.0% to 91.7%) | 72.4% | 75.0% | 93.9% | 165 | 55 | 63 | 973 |

Check: the random forest on unseen sessions gives the confusion matrix of model v2 (docs\results\2026-11-23-model-v2\confusion_band.csv): TP 167, FN 53, FP 77, TN 959.

## 95% intervals of the random forest's balanced accuracy on unseen sessions

- Sessions drawn with replacement, the method of the intervals quoted until now (a draw with no near session counted by its specificity alone): 70.4% to 95.6%
- Same draws, the 30 of 2000 draws with no near session left out (balanced accuracy needs both classes): 70.4% to 95.4%
- Stratified: the 4 near and the 20 not-near sessions drawn separately, so every draw has both classes: 73.3% to 93.9%

## Paired differences in balanced accuracy, unseen sessions (algorithm minus random forest)

Bootstrap over sessions, sessions drawn with replacement:

| Algorithm | Mean difference | 95% interval | Share of draws above the forest |
| --- | --: | --: | --: |
| RSSI threshold | +6.6% | +2.1% to +14.5% | 98% |
| Logistic regression | +2.3% | -0.1% to +4.1% | 95% |
| Decision tree | -16.7% | -35.0% to +2.2% | 3% |

Bootstrap over sessions, stratified by band:

| Algorithm | Mean difference | 95% interval | Share of draws above the forest |
| --- | --: | --: | --: |
| RSSI threshold | +6.6% | +2.3% to +12.0% | 100% |
| Logistic regression | +2.2% | +0.2% to +3.9% | 99% |
| Decision tree | -16.8% | -30.8% to -2.7% | 0% |

RSSI threshold chosen on each unseen-session fold's training windows (dBm): -67.8, -71.2, -71.2, -71.2, -71.2

## Device type, unseen device (a phone held out; the other devices for training)

| Held-out phone | Windows | Called phone | Called earpiece |
| --- | --: | --: | --: |
| phone B | 385 | 385 (100.0%) | 0 |
| phone B class | 164 | 164 (100.0%) | 0 |
| phone C class | 327 | 318 (97.2%) | 9 |

## Errors of the random forest on unseen sessions

| Device | Distance (m) | Windows | Median of window median RSSI (dBm) | FN | FP |
| --- | --: | --: | --: | --: | --: |
| earpiece B class | 0.5 | 55 | -64.0 | 29 | 0 |
| earpiece B class | 1.0 | 55 | -73.5 | 0 | 14 |
| earpiece B class | 2.0 | 54 | -78.0 | 0 | 7 |
| earpiece B class | 3.0 | 55 | -77.5 | 0 | 1 |
| phone B | 0.5 | 55 | -63.5 | 4 | 0 |
| phone B | 1.0 | 55 | -67.0 | 0 | 55 |
| phone B class | 0.5 | 55 | -62.0 | 17 | 0 |
| phone C class | 0.5 | 55 | -65.0 | 3 | 0 |

Window median RSSI (dBm) of missed near windows (n = 53): median -66.0, 25th to 75th percentile -70.0 to -62.0
Window median RSSI (dBm) of false near windows (n = 77): median -67.0, 25th to 75th percentile -68.0 to -64.5
Window median RSSI (dBm) of near windows called near (n = 167): median -63.0, 25th to 75th percentile -65.0 to -61.0
Window median RSSI (dBm) of not-near windows called not near (n = 959): median -80.0, 25th to 75th percentile -88.0 to -77.0
Sessions with at least one error: 8 of 24

