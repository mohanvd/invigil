"""CSV files and report.md for the live tests (invigil test ...).

Every live test appends its rows to CSV files in one folder per day,
docs/results/<date>-live-tests/, and report.md is rebuilt from all of them
after every run. The Results page of the dashboard reads the same files
through results.py, so both always show the same numbers.
"""

from __future__ import annotations

import csv
from pathlib import Path

import numpy as np

# Design requirement targets, as in CLAUDE.md.
RESPONSE_TARGET_S = 5.0  # DR1
LATENCY_TARGET_S = 2.0  # DR4
FALSE_ALARM_TARGET_PER_H = 1.0  # DR5
FALSE_ALARM_MIN_MINUTES = 60.0  # DR5 is per exam hour, so it needs an hour of listening
RANGE_TARGET_M = 3.0  # DR6
# A distance counts as covered when the device was detected in at least this
# share of its trials (9 of 10).
RANGE_MIN_RATE = 0.9

FILES = {
    "runs": "runs.csv",
    "response": "response.csv",
    "range": "range.csv",
    "falsealarm": "falsealarm.csv",
    "falsealarm_alerts": "falsealarm_alerts.csv",
    "cloud": "cloud.csv",
}
COLUMNS = {
    "runs": ["run", "test", "started", "fw", "clock_offset_ms", "min_rssi", "whitelisted"],
    "response": [
        "run", "trial", "detected", "addr", "type", "type_conf", "band", "band_conf", "rssi",
        "response_s", "transport_s", "detector_s", "dashboard_s", "alert_latency_s", "clear_s",
    ],
    "range": [
        "run", "distance_m", "trial", "detected", "addr", "type", "band", "near_share", "detections",
        "median_rssi", "readings", "ble_readings_all", "other_devices", "first_detection_s",
    ],
    "falsealarm": [
        "run", "started", "planned_min", "minutes", "alerts", "alerts_per_hour",
        "ble_readings", "devices_heard", "offline_s", "stopped_early",
    ],
    "falsealarm_alerts": ["run", "time", "elapsed_s", "addr", "type", "type_conf", "band", "rssi"],
    "cloud": ["run", "alert", "node", "addr", "type", "band", "received", "local_s", "cloud_back_s",
              "unit_to_cloud_s"],
}
# The cloud.csv columns that are times, in report order, with how the report names them.
CLOUD_TIMES = (
    ("local_s", "Unit to laptop (local broker)"),
    ("cloud_back_s", "Laptop to the cloud broker and back"),
    ("unit_to_cloud_s", "Unit to the copy back from the cloud"),
)

# The response.csv columns that are times, in report order, with how the report names them.
RESPONSE_TIMES = (
    ("response_s", "Response: switch on to alert (DR1)"),
    ("transport_s", "Transport: first reading, unit to laptop"),
    ("detector_s", "Detector: laptop receive to detection published"),
    ("dashboard_s", "Dashboard: detection published to on screen"),
    ("alert_latency_s", "Alert latency: unit to on screen (DR4)"),
    ("clear_s", "Clear: switch off to alert cleared"),
)


def append(folder: Path, kind: str, row: dict) -> Path:
    """Add one row to <folder>/<kind>.csv, writing the header if the file is new."""
    path = Path(folder) / FILES[kind]
    path.parent.mkdir(parents=True, exist_ok=True)
    new = not path.exists() or path.stat().st_size == 0
    with open(path, "a", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=COLUMNS[kind], extrasaction="ignore")
        if new:
            writer.writeheader()
        writer.writerow({k: fmt_cell(row.get(k)) for k in COLUMNS[kind]})
    return path


def fmt_cell(value) -> str:
    if value is None:
        return ""
    if isinstance(value, bool):
        return "yes" if value else "no"
    if isinstance(value, float):
        return f"{value:.3f}".rstrip("0").rstrip(".") if value != int(value) else f"{value:.1f}"
    return str(value)


def read(folder: Path, kind: str) -> list[dict]:
    path = Path(folder) / FILES[kind]
    if not path.exists():
        return []
    with open(path, newline="", encoding="utf-8") as f:
        return [dict(r) for r in csv.DictReader(f)]


def num(value) -> float | None:
    """A CSV cell as a number, or None when it is empty or not a number."""
    if value is None or value == "":
        return None
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def yes(value) -> bool:
    return str(value).strip().lower() in ("yes", "true", "1")


def stats(values: list[float]) -> dict | None:
    """n, median, p95 and max, or None when there are no values."""
    v = [x for x in values if x is not None]
    if not v:
        return None
    a = np.array(v, dtype=float)
    return {
        "n": len(v),
        "median": float(np.median(a)),
        "p95": float(np.percentile(a, 95)),
        "max": float(a.max()),
    }


# --- summaries ---------------------------------------------------------------


def response_summary(rows: list[dict]) -> dict:
    """Numbers for DR1 and DR4 over all response trials in rows."""
    trials = len(rows)
    detected = sum(1 for r in rows if yes(r.get("detected")))
    times = {key: stats([num(r.get(key)) for r in rows]) for key, _ in RESPONSE_TIMES}
    responses = [num(r.get("response_s")) for r in rows]
    latencies = [num(r.get("alert_latency_s")) for r in rows]
    measured = [x for x in latencies if x is not None]
    return {
        "trials": trials,
        "detected": detected,
        "times": times,
        # A trial with no alert within the timeout does not meet DR1.
        "response_met": sum(1 for x in responses if x is not None and x <= RESPONSE_TARGET_S),
        "latency_measured": len(measured),
        "latency_met": sum(1 for x in measured if x <= LATENCY_TARGET_S),
    }


def range_summary(rows: list[dict]) -> list[dict]:
    """One entry per distance tested, nearest first."""
    by_distance: dict[float, list[dict]] = {}
    for r in rows:
        d = num(r.get("distance_m"))
        if d is not None:
            by_distance.setdefault(d, []).append(r)
    out = []
    for d in sorted(by_distance):
        rs = by_distance[d]
        detected = [r for r in rs if yes(r.get("detected"))]
        rssi = stats([num(r.get("median_rssi")) for r in rs])
        out.append({
            "distance_m": d,
            "trials": len(rs),
            "detected": len(detected),
            "rate": len(detected) / len(rs),
            "median_rssi": None if rssi is None else rssi["median"],
            "called_near": sum(1 for r in detected if r.get("band") == "near"),
        })
    return out


def range_value(per_distance: list[dict]) -> float | None:
    """The farthest distance where the device was detected in at least RANGE_MIN_RATE of trials."""
    covered = [p["distance_m"] for p in per_distance if p["rate"] >= RANGE_MIN_RATE]
    return max(covered) if covered else None


def falsealarm_summary(runs: list[dict]) -> dict:
    minutes = sum(num(r.get("minutes")) or 0.0 for r in runs)
    alerts = sum(int(num(r.get("alerts")) or 0) for r in runs)
    return {
        "runs": len(runs),
        "minutes": minutes,
        "alerts": alerts,
        "per_hour": alerts / (minutes / 60) if minutes > 0 else None,
    }


# --- design requirement status -------------------------------------------------


def cloud_summary(rows: list[dict]) -> dict:
    """How many alerts came back from the cloud, and the times of those that did."""
    return {
        "alerts": len(rows),
        "received": sum(1 for r in rows if yes(r.get("received"))),
        "times": {key: stats([num(r.get(key)) for r in rows]) for key, _ in CLOUD_TIMES},
    }


def dr1_status(s: dict) -> str:
    if s["trials"] == 0:
        return "pending"
    return "pass" if s["response_met"] == s["trials"] else "fail"


def dr4_status(s: dict) -> str:
    if s["latency_measured"] == 0:
        return "pending"
    return "pass" if s["latency_met"] == s["latency_measured"] else "fail"


def dr5_status(s: dict) -> str:
    if s["per_hour"] is None or s["minutes"] < FALSE_ALARM_MIN_MINUTES:
        return "pending"
    return "pass" if s["per_hour"] <= FALSE_ALARM_TARGET_PER_H else "fail"


def dr6_status(per_distance: list[dict]) -> str:
    value = range_value(per_distance)
    if value is not None and value >= RANGE_TARGET_M:
        return "pass"
    if any(p["distance_m"] >= RANGE_TARGET_M for p in per_distance):
        return "fail"
    return "pending"


# --- report.md -------------------------------------------------------------------


def s2(x: float | None) -> str:
    return "" if x is None else f"{x:.2f} s"


def write_report(folder: Path) -> Path:
    """Rebuild <folder>/report.md from every CSV in the folder. Numbers only."""
    folder = Path(folder)
    runs = read(folder, "runs")
    lines = [f"# Live tests: {folder.name.removesuffix('-live-tests')}", ""]
    if runs:
        lines += [
            "| Run | Test | Started | Firmware | Laptop clock vs NTP | Min RSSI | Whitelisted |",
            "| --- | --- | --- | --- | --- | --- | --- |",
        ]
        for r in runs:
            off = num(r.get("clock_offset_ms"))
            clock = "unknown" if off is None else f"{off:+.0f} ms"
            lines.append(
                f"| {r['run']} | {r['test']} | {r['started']} | {r['fw']} | {clock} | "
                f"{r['min_rssi']} dBm | {r['whitelisted']} |"
            )
        lines.append("")
    lines.append("Files: " + ", ".join(f"`{name}`" for name in FILES.values() if (folder / name).exists()) + ".")
    lines.append("")

    response = read(folder, "response")
    if response:
        s = response_summary(response)
        lines += [
            "## Response time and alert latency (DR1, DR4)",
            "",
            f"Trials: {s['trials']}. Alert within the timeout: {s['detected']} of {s['trials']}.",
            "",
            "| Time | Trials | Median | p95 | Max | Met target |",
            "| --- | --- | --- | --- | --- | --- |",
        ]
        for key, label in RESPONSE_TIMES:
            t = s["times"][key]
            met = ""
            if key == "response_s":
                met = f"{s['response_met']} of {s['trials']} (at most {RESPONSE_TARGET_S:g} s)"
            elif key == "alert_latency_s":
                met = f"{s['latency_met']} of {s['latency_measured']} (within {LATENCY_TARGET_S:g} s)"
            if t is None:
                lines.append(f"| {label} | 0 | | | | {met} |")
            else:
                lines.append(f"| {label} | {t['n']} | {s2(t['median'])} | {s2(t['p95'])} | {s2(t['max'])} | {met} |")
        lines += ["", f"DR1: {dr1_status(s)}. DR4: {dr4_status(s)}.", ""]

    ranges = read(folder, "range")
    if ranges:
        per = range_summary(ranges)
        value = range_value(per)
        lines += [
            "## Detection range (DR6)",
            "",
            "| Distance | Trials | Detected | Rate | Median RSSI | Called near |",
            "| --- | --- | --- | --- | --- | --- |",
        ]
        for p in per:
            rssi = "" if p["median_rssi"] is None else f"{p['median_rssi']:.0f} dBm"
            lines.append(
                f"| {p['distance_m']:g} m | {p['trials']} | {p['detected']} | {p['rate'] * 100:.0f}% | "
                f"{rssi} | {p['called_near']} of {p['detected']} |"
            )
        covered = "none" if value is None else f"{value:g} m"
        lines += [
            "",
            f"Farthest distance detected in at least {RANGE_MIN_RATE * 100:.0f}% of trials: {covered}. "
            f"DR6 (at least {RANGE_TARGET_M:g} m): {dr6_status(per)}.",
            "",
        ]

    fa_runs = read(folder, "falsealarm")
    if fa_runs:
        s = falsealarm_summary(fa_runs)
        lines += [
            "## False alarms (DR5)",
            "",
            "| Run | Started | Minutes | Alerts | Per hour | BLE readings | Devices heard | Unit offline | Stopped early |",
            "| --- | --- | --- | --- | --- | --- | --- | --- | --- |",
        ]
        for r in fa_runs:
            per_h = num(r.get("alerts_per_hour"))
            lines.append(
                f"| {r['run']} | {r['started']} | {num(r['minutes']):.1f} | {r['alerts']} | "
                f"{'' if per_h is None else f'{per_h:.2f}'} | {r['ble_readings']} | {r['devices_heard']} | "
                f"{r['offline_s']} s | {r['stopped_early']} |"
            )
        per_h = "" if s["per_hour"] is None else f"{s['per_hour']:.2f}"
        lines += [
            f"| All | | {s['minutes']:.1f} | {s['alerts']} | {per_h} | | | | |",
            "",
            f"DR5 (at most {FALSE_ALARM_TARGET_PER_H:g} per hour, over at least {FALSE_ALARM_MIN_MINUTES:g} minutes): "
            f"{dr5_status(s)}.",
            "",
        ]
        alerts = read(folder, "falsealarm_alerts")
        if alerts:
            lines += ["| Run | Time | Minute | Hash | Type | Band | RSSI |", "| --- | --- | --- | --- | --- | --- | --- |"]
            for a in alerts:
                minute = (num(a.get("elapsed_s")) or 0) / 60
                lines.append(
                    f"| {a['run']} | {a['time']} | {minute:.1f} | `{a['addr']}` | {a['type']} | {a['band']} | "
                    f"{a['rssi']} dBm |"
                )
            lines.append("")

    cloud = read(folder, "cloud")
    if cloud:
        s = cloud_summary(cloud)
        lines += [
            "## Alerts to the cloud",
            "",
            f"Alerts published on the laptop: {s['alerts']}. Came back from the cloud broker: "
            f"{s['received']} of {s['alerts']}.",
            "",
            "| Time | Alerts | Median | p95 | Max |",
            "| --- | --- | --- | --- | --- |",
        ]
        for key, label in CLOUD_TIMES:
            t = s["times"][key]
            if t is None:
                lines.append(f"| {label} | 0 | | | |")
            else:
                lines.append(f"| {label} | {t['n']} | {s2(t['median'])} | {s2(t['p95'])} | {s2(t['max'])} |")
        lines += [
            "",
            "The broker's own arrival time cannot be seen from the laptop, so the time to reach it is at "
            "most the time back.",
            "",
        ]

    path = folder / "report.md"
    path.write_text("\n".join(lines).rstrip() + "\n", encoding="utf-8")
    return path
