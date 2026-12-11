"""The Results page's numbers come from docs/results, the same as report.md."""

import json

from invigil import dashboard, results, testreport
from invigil.__main__ import main


def write_csv(path, header, rows):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join([header, *rows]) + "\n", encoding="utf-8")


def make_results(base):
    live = base / "2026-12-07-live-tests"
    for i, (resp, lat) in enumerate([(1.0, 0.3), (1.5, 0.5), (2.0, None)], 1):
        testreport.append(live, "response", {"run": "R1", "trial": i, "detected": True,
                                              "response_s": resp, "alert_latency_s": lat})
    for d in (3.0, 3.5):
        for t in range(10):
            testreport.append(live, "range", {"run": "R2", "distance_m": d, "trial": t,
                                               "detected": not (d == 3.5 and t < 2), "median_rssi": -70})
    testreport.append(live, "falsealarm", {"run": "R3", "minutes": 60.0, "alerts": 1})
    write_csv(base / "2026-11-23-model-v2" / "confusion_type.csv", ",phone,earpiece", ["phone,9,1", "earpiece,0,10"])
    write_csv(base / "2026-11-23-model-v2" / "confusion_band.csv", ",near,not_near", ["near,3,1", "not_near,2,14"])
    write_csv(base / "2026-11-22-calibration" / "summary.csv", "device,type,distance_m,rssi_median",
              ["phone B,phone,0.5,-60", "phone B,phone,2.0,-80"])
    # A summary.csv that is not a calibration is never read as one.
    write_csv(base / "2026-12-01-other" / "summary.csv", "device,type,distance_m,rssi_median", ["x,phone,9,-1"])


def test_report_has_every_requirement_from_the_csv_files(tmp_path):
    make_results(tmp_path)
    r = results.build(tmp_path, now=0)
    values = {q["id"]: q["value"] for q in r["requirements"]}
    assert [q["id"] for q in r["requirements"]] == [1, 2, 3, 4, 5, 6]
    assert values[1] == 1.5  # median response
    assert values[2] == 95.0  # 19 of 20 windows right
    assert values[3] == round(100 * (3 / 4 + 14 / 16) / 2, 4)  # balanced, not plain accuracy
    assert 0.48 <= values[4] <= 0.5  # p95 of the two measured latencies
    assert values[5] == 1.0
    assert values[6] == 3.0  # 8 of 10 at 3.5 m is under 90%
    assert r["sample"] is False and r["cloud"] is None
    assert r["typeMatrix"] == {"labels": ["phone", "earpiece"], "counts": [[9, 1], [0, 10]]}
    assert [(p["distanceM"], p["band"]) for p in r["rssiByDistance"]] == [(0.5, "near"), (2.0, "not_near")]


def test_cloud_results_come_through_once_the_cloud_test_has_run(tmp_path):
    make_results(tmp_path)
    live = tmp_path / "2026-12-07-live-tests"
    for back in (0.2, 0.4, None):
        testreport.append(live, "cloud", {"run": "R4", "received": back is not None, "cloud_back_s": back})
    cloud = results.build(tmp_path)["cloud"]
    assert cloud["alerts"] == 3 and cloud["received"] == 2 and abs(cloud["medianBackS"] - 0.3) < 1e-9


def test_nothing_measured_gives_no_report(tmp_path):
    assert results.build(tmp_path) is None
    assert results.write(tmp_path / "out.json", tmp_path) is None


def test_write_leaves_the_file_alone_when_only_the_time_changed(tmp_path):
    make_results(tmp_path)
    out = tmp_path / "out.json"
    results.write(out, tmp_path)
    first = out.read_text(encoding="utf-8")
    results.write(out, tmp_path)
    assert out.read_text(encoding="utf-8") == first


def test_the_bundled_file_matches_docs_results():
    bundled = json.loads(results.OUT.read_text(encoding="utf-8"))
    fresh = results.build()
    assert {**bundled, "generatedAt": 0} == {**fresh, "generatedAt": 0}, "run: python -m invigil results"


def test_demo_url_and_fullscreen_command(tmp_path):
    assert dashboard.demo_url(8080) == "http://127.0.0.1:8080/?source=demo#/live"
    assert dashboard.demo_url(9000, "results").endswith(":9000/?source=demo#/results")
    cmd = dashboard.fullscreen_cmd(tmp_path / "msedge.exe", "http://x", tmp_path / "p")
    assert "--start-fullscreen" in cmd and cmd[-1] == "http://x" and f"--user-data-dir={tmp_path / 'p'}" in cmd


def test_site_text_counts_as_a_dashboard_source():
    assert results.ROOT / "docs" / "site-text.md" in dashboard.EXTRA_SOURCES


def test_results_command_writes_the_file(monkeypatch, tmp_path):
    make_results(tmp_path)
    out = tmp_path / "measured.json"
    monkeypatch.setattr(results, "OUT", out)
    monkeypatch.setattr(results, "RESULTS", tmp_path)
    assert main(["results"]) == 0
    assert json.loads(out.read_text(encoding="utf-8"))["requirements"][0]["value"] == 1.5
