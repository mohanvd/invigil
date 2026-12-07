"""Compare four ways to decide near / not near on the calibration sessions of
2026-11-22, with the same folds, and check the models on devices they never saw.

Run from the repo root (needs the labelled sessions in data/raw/, which stay on the laptop):
    python docs/results/2026-12-07-model-comparison/compare.py

Validation, identical for every algorithm:
- Unseen sessions: the 5 grouped folds of ml/train.py (GroupKFold over the
  session name). A whole session is in exactly one test fold, never split, so
  no 5 s window is tested by a model that saw a window of the same session.
- Unseen device: leave one device out. The model is trained on the other three
  devices and tested on every session of the held-out device.
Everything that is learned (the threshold, the scaling, the trees) is fitted
on the training part of each fold only. No hyperparameter is tuned: each
algorithm has one fixed configuration, written in CONFIG below.

Metrics are pooled over the out-of-fold predictions of all windows, with near
as the positive class. 95% intervals: bootstrap over sessions (2,000 draws,
seed 0); the 24 sessions are drawn with replacement and the metric is
recomputed on the held-out windows of the drawn sessions. Windows are not
resampled one by one, because neighbouring windows share 4 s of readings.

Writes next to this file (no hashed addresses; a window is named by its
session and start time):
    folds.csv          session, device, distance, unseen-session fold
    predictions.csv    every window: true band, RSSI median, fold, each algorithm's prediction
    results.csv        metrics per algorithm and validation, with 95% intervals
    errors.csv         the random forest's errors by device and distance
    run_output.md      everything printed
"""

from __future__ import annotations

import io
import json
import sys
from contextlib import redirect_stdout
from pathlib import Path

import numpy as np
import pandas as pd
import sklearn
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import balanced_accuracy_score, confusion_matrix
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.tree import DecisionTreeClassifier

sys.path.insert(0, ".")
sys.path.insert(0, "docs/results/2026-11-23-model-v2")
import make_checks  # noqa: E402  (loads the sessions with their device and distance)
from ml import train  # noqa: E402
from ml.features import BAND_FEATURE_COLS, FEATURE_COLS  # noqa: E402

OUT = Path(__file__).resolve().parent
V2 = Path("docs/results/2026-11-23-model-v2")
SEED = 0
DRAWS = 2000
POS, NEG = "near", "not_near"

CONFIG = {
    "threshold": "near when the window's median RSSI >= t; t is the midpoint between two neighbouring "
                 "training values that gives the highest balanced accuracy on the training windows",
    "logistic": "StandardScaler + LogisticRegression(C=1.0, class_weight='balanced', max_iter=1000), "
                "the 5 band features",
    "tree": "DecisionTreeClassifier(max_depth=8, min_samples_leaf=3, class_weight='balanced', "
            "random_state=0), the 5 band features",
    "forest": "ml.train.make_model(): RandomForestClassifier(n_estimators=200, max_depth=8, "
              "min_samples_leaf=3, class_weight='balanced', random_state=0), the 5 band features "
              "(the model in use)",
}
NAMES = {"threshold": "RSSI threshold", "logistic": "Logistic regression", "tree": "Decision tree",
         "forest": "Random forest (in use)"}


class Threshold:
    """One cut on the median RSSI, chosen on the training windows only."""

    def fit(self, X, y):
        r = X[:, BAND_FEATURE_COLS.index("rssi_median")]
        v = np.unique(r)
        cuts = (v[:-1] + v[1:]) / 2
        best = max(cuts, key=lambda t: balanced_accuracy_score(y, np.where(r >= t, POS, NEG)))
        self.t = float(best)
        return self

    def predict(self, X):
        return np.where(X[:, BAND_FEATURE_COLS.index("rssi_median")] >= self.t, POS, NEG)


def make(name):
    if name == "threshold":
        return Threshold()
    if name == "logistic":
        return make_pipeline(StandardScaler(),
                             LogisticRegression(C=1.0, class_weight="balanced", max_iter=1000))
    if name == "tree":
        return DecisionTreeClassifier(max_depth=8, min_samples_leaf=3, class_weight="balanced", random_state=SEED)
    return train.make_model()


def metrics(y, p) -> dict:
    tp = int(((y == POS) & (p == POS)).sum())
    fn = int(((y == POS) & (p == NEG)).sum())
    fp = int(((y == NEG) & (p == POS)).sum())
    tn = int(((y == NEG) & (p == NEG)).sum())
    prec = tp / (tp + fp) if tp + fp else float("nan")
    rec = tp / (tp + fn) if tp + fn else float("nan")
    spec = tn / (tn + fp) if tn + fp else float("nan")
    f1 = 2 * tp / (2 * tp + fp + fn) if tp else 0.0
    return {"tp": tp, "fn": fn, "fp": fp, "tn": tn, "balanced": (rec + spec) / 2, "f1": f1,
            "precision": prec, "recall": rec, "specificity": spec,
            "accuracy": (tp + tn) / len(y)}


def bootstrap(sessions, y, p, keys) -> dict:
    """2.5th and 97.5th percentiles of each metric over session draws."""
    rng = np.random.default_rng(SEED)
    names = np.unique(sessions)
    idx = {s: np.flatnonzero(sessions == s) for s in names}
    vals = {k: [] for k in keys}
    for _ in range(DRAWS):
        take = np.concatenate([idx[s] for s in rng.choice(names, size=len(names), replace=True)])
        m = metrics(y[take], p[take])
        for k in keys:
            vals[k].append(m[k])
    return {k: (float(np.nanpercentile(v, 2.5)), float(np.nanpercentile(v, 97.5))) for k, v in vals.items()}


def draws(sessions, y, stratified: bool):
    """DRAWS lists of window indices, each from 24 sessions drawn with replacement.
    stratified: the 4 near sessions and the 20 not-near sessions are drawn
    separately, so every draw keeps both classes (the design fixed one near
    session per device)."""
    rng = np.random.default_rng(SEED)
    names = np.unique(sessions)
    idx = {s: np.flatnonzero(sessions == s) for s in names}
    band = {s: y[idx[s][0]] for s in names}
    pools = [[s for s in names if band[s] == POS], [s for s in names if band[s] == NEG]] if stratified else [list(names)]
    for _ in range(DRAWS):
        yield np.concatenate([idx[s] for pool in pools for s in rng.choice(pool, size=len(pool), replace=True)])


def paired(sessions, y, preds: dict, base: str, stratified: bool) -> dict:
    """Balanced accuracy of each algorithm minus base's, on the same session draws: 95% interval."""
    diffs = {k: [] for k in preds if k != base}
    for take in draws(sessions, y, stratified):
        b = metrics(y[take], preds[base][take])["balanced"]
        for k in diffs:
            diffs[k].append(metrics(y[take], preds[k][take])["balanced"] - b)
    return {k: (float(np.nanmean(v)), float(np.nanpercentile(v, 2.5)), float(np.nanpercentile(v, 97.5)),
                float(np.mean(np.array(v) > 0))) for k, v in diffs.items()}


def cross_val(df, name, splits, cols):
    X = df[cols].to_numpy(dtype=float)
    y = df["band"].to_numpy()
    pred = np.empty(len(y), dtype=object)
    for tr, te in splits:
        pred[te] = make(name).fit(X[tr], y[tr]).predict(X[te])
    return pred


def main() -> None:
    df, _ = make_checks.load()
    df = df.reset_index(drop=True)
    y = df["band"].to_numpy()
    sessions = df["session"].to_numpy()
    print(f"scikit-learn {sklearn.__version__}, numpy {np.__version__}, pandas {pd.__version__}")
    print(f"{len(df)} windows (5 s, 1 s step) from {df['session'].nunique()} sessions of "
          f"{df['device'].nunique()} devices; near (0.5 m) {int((y == POS).sum())}, not near {int((y == NEG).sum())}")
    print()

    # identical folds for every algorithm
    sess_splits = train.folds(df["session"])
    fold = np.empty(len(df), dtype=int)
    for k, (_, te) in enumerate(sess_splits):
        fold[te] = k + 1
    for tr, te in sess_splits:
        assert not set(sessions[tr]) & set(sessions[te])
    devices = sorted(df["device"].unique())
    dev_splits = [(np.flatnonzero(df["device"] != d), np.flatnonzero(df["device"] == d)) for d in devices]

    pd.DataFrame({"session": df["session"], "device": df["device"], "distance_m": df["dist"],
                  "fold": fold}).drop_duplicates("session").sort_values(["fold", "session"]).to_csv(
        OUT / "folds.csv", index=False)

    rows, preds = [], {}
    for valname, splits in (("unseen sessions (5 grouped folds)", sess_splits),
                            ("unseen device (leave one device out)", dev_splits)):
        print(f"## Near / not near, {valname}")
        print()
        print("| Algorithm | Balanced accuracy | F1 (near) | Precision | Recall | Specificity | TP | FN | FP | TN |")
        print("| --- | --: | --: | --: | --: | --: | --: | --: | --: | --: |")
        for name in NAMES:
            p = cross_val(df, name, splits, BAND_FEATURE_COLS)
            m = metrics(y, p)
            ci = bootstrap(sessions, y, p, ["balanced", "f1", "precision", "recall", "specificity"])
            tag = "session" if valname.startswith("unseen sessions") else "device"
            preds[f"{name}_{tag}"] = p
            rows.append({"validation": valname, "algorithm": NAMES[name], **m,
                         **{f"{k}_lo": v[0] for k, v in ci.items()}, **{f"{k}_hi": v[1] for k, v in ci.items()}})
            print(f"| {NAMES[name]} | {m['balanced']:.1%} ({ci['balanced'][0]:.1%} to {ci['balanced'][1]:.1%}) "
                  f"| {m['f1']:.1%} ({ci['f1'][0]:.1%} to {ci['f1'][1]:.1%}) | {m['precision']:.1%} | {m['recall']:.1%} "
                  f"| {m['specificity']:.1%} | {m['tp']} | {m['fn']} | {m['fp']} | {m['tn']} |")
        print()

    # the forest on unseen sessions must be the run of model v2
    f = preds["forest_session"]
    cm = pd.read_csv(V2 / "confusion_band.csv", index_col=0)
    got = confusion_matrix(y, f, labels=[POS, NEG])
    assert (got == cm.loc[[POS, NEG], [POS, NEG]].to_numpy()).all(), f"not the model v2 run: {got.tolist()}"
    print(f"Check: the random forest on unseen sessions gives the confusion matrix of model v2 "
          f"({V2 / 'confusion_band.csv'}): TP {got[0, 0]}, FN {got[0, 1]}, FP {got[1, 0]}, TN {got[1, 1]}.")
    print()

    # the intervals, checked three ways
    print("## 95% intervals of the random forest's balanced accuracy on unseen sessions")
    print()
    rng = np.random.default_rng(SEED)
    names = np.unique(sessions)
    idx = {s: np.flatnonzero(sessions == s) for s in names}
    sk, ours, empty = [], [], 0
    for _ in range(DRAWS):
        take = np.concatenate([idx[s] for s in rng.choice(names, size=len(names), replace=True)])
        if not (y[take] == POS).any():
            empty += 1
        sk.append(balanced_accuracy_score(y[take], f[take]) if (y[take] == POS).any() else
                  float(((y[take] == NEG) & (f[take] == NEG)).sum() / (y[take] == NEG).sum()))
        ours.append(metrics(y[take], f[take])["balanced"])
    strat = [metrics(y[t], f[t])["balanced"] for t in draws(sessions, y, True)]
    pc = lambda v: f"{np.nanpercentile(v, 2.5):.1%} to {np.nanpercentile(v, 97.5):.1%}"
    print(f"- Sessions drawn with replacement, the method of the intervals quoted until now (a draw with "
          f"no near session counted by its specificity alone): {pc(sk)}")
    print(f"- Same draws, the {empty} of {DRAWS} draws with no near session left out (balanced accuracy "
          f"needs both classes): {pc(ours)}")
    print(f"- Stratified: the 4 near and the 20 not-near sessions drawn separately, so every draw has both "
          f"classes: {pc(strat)}")
    print()

    print("## Paired differences in balanced accuracy, unseen sessions (algorithm minus random forest)")
    print()
    sp = {k[:-8]: v for k, v in preds.items() if k.endswith("_session")}
    for strat_flag, label in ((False, "sessions drawn with replacement"), (True, "stratified by band")):
        d = paired(sessions, y, sp, "forest", strat_flag)
        print(f"Bootstrap over sessions, {label}:")
        print()
        print("| Algorithm | Mean difference | 95% interval | Share of draws above the forest |")
        print("| --- | --: | --: | --: |")
        for k, (mean, lo, hi, share) in d.items():
            print(f"| {NAMES[k]} | {mean:+.1%} | {lo:+.1%} to {hi:+.1%} | {share:.0%} |")
        print()

    # thresholds chosen per fold
    X = df[BAND_FEATURE_COLS].to_numpy(dtype=float)
    ts = [Threshold().fit(X[tr], y[tr]).t for tr, _ in sess_splits]
    print("RSSI threshold chosen on each unseen-session fold's training windows (dBm): "
          + ", ".join(f"{t:.1f}" for t in ts))
    print()

    # device type on an unseen phone: only phones can be held out, because the
    # earpiece is the only earpiece and the model would have no earpiece to learn from
    print("## Device type, unseen device (a phone held out; the other devices for training)")
    print()
    Xt = df[FEATURE_COLS].to_numpy(dtype=float)
    yt = df["type"].to_numpy()
    print("| Held-out phone | Windows | Called phone | Called earpiece |")
    print("| --- | --: | --: | --: |")
    type_rows = []
    for d in devices:
        te = np.flatnonzero(df["device"] == d)
        if yt[te[0]] != "phone":
            continue
        tr = np.flatnonzero(df["device"] != d)
        p = train.make_model().fit(Xt[tr], yt[tr]).predict(Xt[te])
        n_ph = int((p == "phone").sum())
        type_rows.append((d, len(te), n_ph))
        print(f"| {d} | {len(te)} | {n_ph} ({n_ph / len(te):.1%}) | {len(te) - n_ph} |")
    print()

    # error analysis of the forest on unseen sessions
    print("## Errors of the random forest on unseen sessions")
    print()
    err = df.assign(pred=f)
    err["error"] = np.where((err["band"] == POS) & (err["pred"] == NEG), "missed near (FN)",
                            np.where((err["band"] == NEG) & (err["pred"] == POS), "false near (FP)", ""))
    tab = err.groupby(["device", "dist"]).agg(
        windows=("band", "size"),
        median_rssi=("rssi_median", "median"),
        fn=("error", lambda s: int((s == "missed near (FN)").sum())),
        fp=("error", lambda s: int((s == "false near (FP)").sum())),
    ).reset_index()
    tab.to_csv(OUT / "errors.csv", index=False)
    print("| Device | Distance (m) | Windows | Median of window median RSSI (dBm) | FN | FP |")
    print("| --- | --: | --: | --: | --: | --: |")
    for r in tab.itertuples():
        if r.fn or r.fp:
            print(f"| {r.device} | {r.dist:.1f} | {r.windows} | {r.median_rssi:.1f} | {r.fn} | {r.fp} |")
    print()
    fn = err[err["error"] == "missed near (FN)"]["rssi_median"]
    fp = err[err["error"] == "false near (FP)"]["rssi_median"]
    ok_near = err[(err["band"] == POS) & (err["pred"] == POS)]["rssi_median"]
    ok_far = err[(err["band"] == NEG) & (err["pred"] == NEG)]["rssi_median"]
    q = lambda s: f"median {s.median():.1f}, 25th to 75th percentile {s.quantile(.25):.1f} to {s.quantile(.75):.1f}"
    print(f"Window median RSSI (dBm) of missed near windows (n = {len(fn)}): {q(fn)}")
    print(f"Window median RSSI (dBm) of false near windows (n = {len(fp)}): {q(fp)}")
    print(f"Window median RSSI (dBm) of near windows called near (n = {len(ok_near)}): {q(ok_near)}")
    print(f"Window median RSSI (dBm) of not-near windows called not near (n = {len(ok_far)}): {q(ok_far)}")
    print(f"Sessions with at least one error: {err[err['error'] != '']['session'].nunique()} of {err['session'].nunique()}")
    print()

    out = pd.DataFrame({"session": df["session"], "t_start": df["t_start"], "device": df["device"],
                        "distance_m": df["dist"], "fold": fold, "true_band": y,
                        "rssi_median": df["rssi_median"]})
    for k, v in preds.items():
        out[f"pred_{k}"] = v
    out.to_csv(OUT / "predictions.csv", index=False)
    pd.DataFrame(rows).to_csv(OUT / "results.csv", index=False, float_format="%.4f")
    (OUT / "config.json").write_text(json.dumps({"seed": SEED, "bootstrap_draws": DRAWS, "positive_class": POS,
                                                 "features": BAND_FEATURE_COLS, "algorithms": CONFIG,
                                                 "folds": "ml.train.folds: GroupKFold(n_splits=5) over the session name",
                                                 "unseen_device": "leave one device out over the 4 devices"},
                                                indent=2), encoding="utf-8")


if __name__ == "__main__":
    buf = io.StringIO()
    with redirect_stdout(buf):
        main()
    text = buf.getvalue()
    (OUT / "run_output.md").write_text("# Model comparison, run output\n\n" + text, encoding="utf-8")
    print(text)
