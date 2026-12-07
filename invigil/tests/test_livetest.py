"""The live test helper, driven by scripted traffic instead of a real unit (a replay)."""

import json
import threading
import time

import pytest

from invigil import livetest, testreport
from server import contract
from server.config import Config

T0 = 1_760_000_000_000


def ble(ts_list, addr="a91f03c2d4e8", rssi=-50):
    return json.dumps({
        "ts": ts_list[-1], "node": "N1",
        "readings": [{"ts": t, "addr": addr, "rssi": rssi, "mfr": "0x004C"} for t in ts_list],
    }).encode()


def detection(ts, addr="a91f03c2d4e8", type_="phone", band="near"):
    return json.dumps({"ts": ts, "node": "N1", "addr": addr, "type": type_, "type_conf": 0.9,
                       "band": band, "band_conf": 0.8, "rssi": -50}).encode()


def ack(ts, rx_ts, shown_ts, addr="a91f03c2d4e8"):
    return json.dumps({"ts": ts, "node": "N1", "addr": addr, "rx_ts": rx_ts, "shown_ts": shown_ts}).encode()


def test_hub_corrects_dashboard_times_by_the_ntp_offset():
    hub = livetest.Hub(offset_ms=200)
    hub.handle(contract.ACK_TOPIC, ack(T0, T0 + 500, T0 + 700))
    assert hub.acks[0]["rx_ts"] == T0 + 700
    assert hub.acks[0]["shown_ts"] == T0 + 900


def test_hub_rejects_bad_messages_and_counts_them():
    hub = livetest.Hub()
    hub.handle("invigil/node/N1/ble", b"not json")
    hub.handle(contract.ACK_TOPIC, b'{"ts": 1}')
    assert hub.rejected == 2


def test_response_trial_measures_each_stage(monkeypatch):
    monkeypatch.setattr(livetest, "CLEAR_QUIET_S", 0.4)
    monkeypatch.setattr(livetest, "beep", lambda kind: None)
    hub = livetest.Hub()
    cfg = Config()
    started = hub.clock_ms()

    def feed():
        time.sleep(0.2)
        first = int(hub.clock_ms()) - 100  # the unit heard the first advertisement 100 ms ago
        hub.handle("invigil/node/N1/ble", ble([first, first + 50]))
        time.sleep(0.1)
        hub.handle("invigil/node/N1/detection", detection(first + 50))
        time.sleep(0.1)
        now = int(hub.clock_ms())
        hub.handle(contract.ACK_TOPIC, ack(first + 50, now - 100, now))
        time.sleep(0.3)  # then the device goes quiet

    t = threading.Thread(target=feed)
    t.start()
    row = livetest.response_trial(hub, cfg, 1, 1)
    t.join()
    assert row["detected"] is True
    assert row["type"] == "phone" and row["band"] == "near"
    assert 0.25 < row["response_s"] < 0.9  # first reading to alert drawn (about 0.3 s)
    assert 0.1 < row["alert_latency_s"] < row["response_s"]
    assert row["transport_s"] > 0 and row["detector_s"] > 0 and row["dashboard_s"] > 0
    assert row["clear_s"] is not None
    assert started < hub.clock_ms()


def test_response_trial_ignores_devices_that_were_already_there(monkeypatch):
    monkeypatch.setattr(livetest, "RESPONSE_TIMEOUT_S", 0.5)
    monkeypatch.setattr(livetest, "CLEAR_QUIET_S", 0.1)
    monkeypatch.setattr(livetest, "beep", lambda kind: None)
    hub = livetest.Hub()
    now = int(hub.clock_ms())
    hub.handle("invigil/node/N1/ble", ble([now - 1000, now - 900], addr="0f5e2b7a91c4"))
    hub.handle("invigil/node/N1/detection", detection(now - 900, addr="0f5e2b7a91c4"))
    row = livetest.response_trial(hub, Config(), 1, 1)
    assert row["detected"] is False


def test_report_counts_trials_from_the_rows(tmp_path):
    for i, (resp, lat) in enumerate([(1.2, 0.8), (1.8, 1.1), (5.5, 2.6)], start=1):
        testreport.append(tmp_path, "response", {
            "run": "R1", "trial": i, "detected": True, "response_s": resp, "alert_latency_s": lat,
        })
    s = testreport.response_summary(testreport.read(tmp_path, "response"))
    assert s["response_met"] == 2 and s["latency_met"] == 2
    assert testreport.dr1_status(s) == "fail"


def test_add_to_whitelist_creates_and_extends_the_list(tmp_path):
    cfg = tmp_path / "config.toml"
    cfg.write_text('[mqtt]\nhost = "localhost"\n', encoding="utf-8")
    assert livetest.add_to_whitelist(["a91f03c2d4e8"], cfg) == ["a91f03c2d4e8"]
    assert livetest.add_to_whitelist(["a91f03c2d4e8", "0f5e2b7a91c4"], cfg) == ["a91f03c2d4e8", "0f5e2b7a91c4"]
    text = cfg.read_text(encoding="utf-8")
    assert text.count("[whitelist]") == 1 and '[mqtt]\nhost = "localhost"' in text
    from server.config import load_config
    assert load_config(cfg).allowed == ("a91f03c2d4e8", "0f5e2b7a91c4")


def test_add_to_whitelist_rejects_raw_addresses(tmp_path):
    cfg = tmp_path / "config.toml"
    cfg.write_text("", encoding="utf-8")
    with pytest.raises(ValueError):
        livetest.add_to_whitelist(["AA:BB:CC:DD:EE:FF"], cfg)
