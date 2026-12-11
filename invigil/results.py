"""The measured results for the dashboard's Results page: python -m invigil results.

Reads the newest live tests, model run and calibration in docs/results and writes
dashboard/src/data/measured-results.json, which the dashboard bundles. The numbers
come from the same CSV files and the same summaries as the live tests' report.md,
so the page and the report always agree. Run it after a new test; invigil start
and invigil demo run it too, before the dashboard is built.
"""

from __future__ import annotations

import csv
import json
import time
from pathlib import Path

from invigil import ROOT, testreport

RESULTS = ROOT / "docs" / "results"
OUT = ROOT / "dashboard" / "src" / "data" / "measured-results.json"
NEAR_LIMIT_M = 1.0  # near means under 1 m from the unit


def newest(base: Path, pattern: str, folders: str = "*") -> Path | None:
    """The newest dated folder in base (matching folders) holding a file named pattern."""
    hits = sorted(p.parent for p in base.glob(f"{folders}/{pattern}"))
    return hits[-1] if hits else None


def read_matrix(path: Path) -> tuple[list[str], list[list[int]]]:
    """A confusion matrix CSV (rows true, columns predicted) as labels and counts."""
    with open(path, newline="", encoding="utf-8") as f:
        rows = list(csv.reader(f))
    labels = rows[0][1:]
    counts = [[int(c) for c in r[1:]] for r in rows[1:]]
    return labels, counts


def accuracy(counts: list[list[int]]) -> float | None:
    total = sum(map(sum, counts))
    return 100 * sum(counts[i][i] for i in range(len(counts))) / total if total else None


def balanced_accuracy(counts: list[list[int]]) -> float | None:
    recalls = [row[i] / sum(row) for i, row in enumerate(counts) if sum(row)]
    return 100 * sum(recalls) / len(recalls) if recalls else None


def rssi_points(summary: Path) -> list[dict]:
    """One point per calibration session: its median RSSI at its distance."""
    points = []
    with open(summary, newline="", encoding="utf-8") as f:
        for r in csv.DictReader(f):
            d, rssi = testreport.num(r.get("distance_m")), testreport.num(r.get("rssi_median"))
            if d is None or rssi is None:
                continue
            points.append({
                "session": f"{r['device']} {d:g} m",
                "type": r["type"],
                "band": "near" if d < NEAR_LIMIT_M else "not_near",
                "distanceM": d,
                "rssi": rssi,
            })
    return points


def requirement(id_: int, value: float | None, note: str) -> dict:
    return {"id": id_, "value": None if value is None else round(value, 4), "note": note}


def build(base: Path | None = None, now: float | None = None) -> dict | None:
    """The ResultsReport the dashboard reads (dashboard/src/data/types.ts), or None
    when docs/results holds no live test and no model run yet."""
    base = RESULTS if base is None else base
    live = newest(base, "response.csv")
    model = newest(base, "confusion_band.csv")
    calib = newest(base, "summary.csv", "*-calibration")
    if live is None and model is None:
        return None

    reqs = []
    sources = []
    if live is not None:
        sources.append(live.name)
        resp = testreport.response_summary(testreport.read(live, "response"))
        t = resp["times"]
        r1, r4 = t["response_s"], t["alert_latency_s"]
        reqs.append(requirement(1, r1 and r1["median"], (
            f"Median of {resp['trials']} live trials, switch on to alert. "
            f"{resp['response_met']} of {resp['trials']} within 5 s."
        ) if r1 else "Not measured yet."))
        reqs.append(requirement(4, r4 and r4["p95"], (
            f"p95 of {r4['n']} live trials, unit reading to the alert on screen "
            f"(median {r4['median']:.2f} s). {resp['latency_met']} of {resp['latency_measured']} within 2 s."
        ) if r4 else "Not measured yet."))
        fa = testreport.falsealarm_summary(testreport.read(live, "falsealarm"))
        reqs.append(requirement(5, fa["per_hour"], (
            f"{fa['alerts']} alerts in {fa['minutes']:.0f} minutes with only allowed devices, in one room."
        ) if fa["per_hour"] is not None else "Not measured yet."))
        per_distance = testreport.range_summary(testreport.read(live, "range"))
        rng = testreport.range_value(per_distance)
        reqs.append(requirement(6, rng, "; ".join(
            f"{p['detected']} of {p['trials']} at {p['distance_m']:g} m" for p in per_distance
        ) + ". Phone only." if per_distance else "Not measured yet."))

    type_matrix = band_matrix = None
    if model is not None:
        sources.append(model.name)
        t_labels, t_counts = read_matrix(model / "confusion_type.csv")
        b_labels, b_counts = read_matrix(model / "confusion_band.csv")
        type_matrix = {"labels": t_labels, "counts": t_counts}
        band_matrix = {"labels": b_labels, "counts": b_counts}
        n_type, n_band = sum(map(sum, t_counts)), sum(map(sum, b_counts))
        reqs.append(requirement(2, accuracy(t_counts), (
            f"{n_type} windows from sessions the model never saw, {' and '.join(t_labels)} only. "
            "The smartwatch is not fully tested."
        )))
        reqs.append(requirement(3, balanced_accuracy(b_counts), (
            f"Balanced accuracy (mean of the near and not-near recalls) on {n_band} windows from "
            f"sessions the model never saw. Plain accuracy {accuracy(b_counts):.1f}%."
        )))

    cloud = None
    cloud_rows = testreport.read(live, "cloud") if live is not None else []
    if cloud_rows:
        s = testreport.cloud_summary(cloud_rows)
        back = s["times"]["cloud_back_s"]
        cloud = {
            "alerts": s["alerts"],
            "received": s["received"],
            "medianBackS": back and back["median"],
            "p95BackS": back and back["p95"],
        }

    return {
        "name": " and ".join(sources),
        "sample": False,
        "generatedAt": int((time.time() if now is None else now) * 1000),
        "requirements": sorted(reqs, key=lambda r: r["id"]),
        "typeMatrix": type_matrix or {"labels": [], "counts": []},
        "bandMatrix": band_matrix or {"labels": [], "counts": []},
        "rssiByDistance": rssi_points(calib / "summary.csv") if calib is not None else [],
        "cloud": cloud,
    }


def write(path: Path | None = None, base: Path | None = None) -> Path | None:
    """Write the report for the dashboard. Leaves the file alone when nothing in it
    but the time changed, so the dashboard is not rebuilt for nothing."""
    path = OUT if path is None else path
    report = build(base)
    if report is None:
        return None
    if path.exists():
        try:
            old = json.loads(path.read_text(encoding="utf-8"))
            if {**old, "generatedAt": 0} == {**report, "generatedAt": 0}:
                return path
        except ValueError:
            pass
    path.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    return path


def main() -> int:
    path = write()
    if path is None:
        print("No live test or model run in docs/results yet.")
        return 1
    print(f"Wrote {path.relative_to(ROOT) if path.is_relative_to(ROOT) else path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
