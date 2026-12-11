"""The cloud bridge and the cloud latency test, without a network."""

from invigil import broker, livetest, testreport
from server import contract
from server.config import Cloud, load_config

CLOUD = Cloud(host="example.emqxsl.com", port=8883, username="u", password="p")


def test_bridge_sends_only_the_alerts_out_over_tls():
    conf = broker.bridge_conf(CLOUD, "ca.pem")
    topics = [line.split() for line in conf.splitlines() if line.startswith("topic ")]
    assert topics == [["topic", "invigil/node/+/detection", "out", "1"]]
    assert "address example.emqxsl.com:8883" in conf
    assert "bridge_cafile ca.pem" in conf and "bridge_insecure false" in conf
    assert " in " not in conf and " both " not in conf


def test_run_config_keeps_the_local_listeners_and_adds_the_bridge(tmp_path):
    path = broker.write_run_conf(CLOUD, "ca.pem", tmp_path / "run.conf")
    text = path.read_text(encoding="utf-8")
    assert broker.CONF.read_text(encoding="utf-8").strip() in text
    assert "connection invigil-cloud" in text


def test_config_reads_the_cloud_section(tmp_path):
    path = tmp_path / "config.toml"
    path.write_text('[cloud]\nhost = "example.emqxsl.com"\nusername = "u"\npassword = "p"\n')
    cfg = load_config(path)
    assert cfg.cloud.enabled and cfg.cloud.port == 8883 and cfg.cloud.username == "u"
    path.write_text("[mqtt]\nhost = \"localhost\"\n")
    assert not load_config(path).cloud.enabled


def alert(rx, ts, addr="a91f03c2d4e8", type_="phone"):
    return livetest.Detection(rx, {"ts": ts, "node": "N1", "addr": addr, "type": type_, "band": "near"})


def test_cloud_rows_match_each_alert_with_its_copy_from_the_cloud():
    local = [alert(1_300, 1_000), alert(2_300, 2_000), alert(2_400, 2_100, type_="allowed")]
    back = {("N1", "a91f03c2d4e8", 1_000): 1_550}
    rows = livetest.cloud_rows(local, back, now_ms=5_000, missing_ms=10_000)
    assert len(rows) == 1  # the second is still in flight, the allowed one raises no alert
    r = rows[0]
    assert r["received"] and r["local_s"] == 0.3 and r["cloud_back_s"] == 0.25 and r["unit_to_cloud_s"] == 0.55
    rows = livetest.cloud_rows(local, back, now_ms=20_000, missing_ms=10_000)
    assert [r["received"] for r in rows] == [True, False]


def test_report_has_a_cloud_section(tmp_path):
    for i, back in enumerate((0.2, 0.3, None), 1):
        testreport.append(tmp_path, "cloud", {
            "run": "R1", "alert": i, "node": "N1", "addr": "a91f03c2d4e8", "type": "phone", "band": "near",
            "received": back is not None, "local_s": 0.4, "cloud_back_s": back,
            "unit_to_cloud_s": None if back is None else 0.4 + back,
        })
    text = testreport.write_report(tmp_path).read_text(encoding="utf-8")
    assert "## Alerts to the cloud" in text and "2 of 3" in text


def test_cloud_check_message_follows_the_contract_and_raises_no_alert():
    p = livetest.check_payload(1_800_000_000_000)
    assert contract.validate("detection", p, "N1")["type"] == "allowed"
    assert p["addr"] == livetest.CHECK_ADDR


def test_probe_says_when_the_cloud_host_is_not_found():
    reason = livetest.probe_cloud(Cloud(host="nonexistent.invalid", port=8883, username="u", password="p"), timeout=2)
    assert "not found" in reason


def test_probe_says_when_nothing_listens_on_the_port():
    reason = livetest.probe_cloud(Cloud(host="127.0.0.1", port=1, username="u", password="p"), timeout=2)
    assert "no connection to port 1" in reason


def test_cloud_rows_time_each_reading_once_when_the_detector_repeats_it():
    # The detector repeats the newest reading (ts 1_000) in later alerts; only the first is timed.
    local = [alert(1_300, 1_000), alert(2_300, 1_000), alert(3_300, 3_000)]
    back = {("N1", "a91f03c2d4e8", 1_000): 1_350, ("N1", "a91f03c2d4e8", 3_000): 3_340}
    rows = livetest.cloud_rows(local, back, now_ms=5_000)
    assert [r["cloud_back_s"] for r in rows] == [0.05, 0.04]
    assert all(r["unit_to_cloud_s"] >= r["local_s"] for r in rows)
