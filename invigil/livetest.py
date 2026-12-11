"""Guided live tests: python -m invigil test response | range | falsealarm | cloud | whitelist.

One program watches the broker while you move a device around the room. It
reads the same MQTT messages as the logger and the dashboard, and writes CSV
files plus report.md to docs/results/<date>-live-tests/ (invigil/testreport.py).

What each time means (all on one clock, the laptop clock corrected by the NTP
offset measured at the start of the run):

- start of transmitting: the first advertisement of the test device that the
  unit heard (its reading ts, set by the unit's SNTP clock);
- response (DR1): the alert drawn on the dashboard minus the start of
  transmitting;
- alert latency (DR4): the alert drawn on the dashboard minus the ts of the
  last reading the detection used (docs/contract.md, Detections);
- the dashboard's own ack gives the time the alert was drawn (Dashboard messages);
- cloud: an alert published on the laptop is forwarded by the Mosquitto bridge to
  the cloud broker, and this program also subscribes to the cloud broker, so it
  sees each alert twice. The time back from the cloud (laptop to the cloud broker
  and back) is an upper bound on the time the alert takes to reach the broker,
  whose own arrival time cannot be seen from here.

The unit scans for part of each cycle, so it can hear a device a little after
it really started. The response time here starts at the first advertisement the
unit heard, which is the earliest moment the system could know about it.
"""

from __future__ import annotations

import json
import os
import re
import socket
import ssl
import statistics
import sys
import threading
import time
from collections import Counter
from dataclasses import dataclass
from datetime import date, datetime
from pathlib import Path
from typing import Callable

import paho.mqtt.client as mqtt

from invigil import ROOT, broker, monitor, ntp, procs, testreport
from server import contract
from server.config import DEFAULT_PATH, Config
from server.detector import models_present

FOLDER_SUFFIX = "live-tests"
TRIALS = 10
RESPONSE_TIMEOUT_S = 60.0  # no alert this long after the ON prompt: the trial failed
ACK_WAIT_S = 6.0  # how long to wait for the dashboard to say it drew an alert
CLEAR_QUIET_S = 7.0  # no detection this long: the alert has cleared (the window is 5 s)
GAP_BETWEEN_TRIALS_S = 20.0  # the device must be silent long enough to leave the baseline
BASELINE_S = 10.0
RANGE_DISTANCES = (3.0, 3.5)
RANGE_TRIES = 10
RANGE_TRY_S = 10.0
RANGE_SETTLE_S = 10.0
FALSEALARM_MINUTES = 60.0
ONLINE_S = monitor.ONLINE_S
MAX_OFFSET_MS = 1000  # more than this and the numbers mean nothing
CLOUD_ALERTS = 20
CLOUD_MISSING_S = 10.0  # an alert not back from the cloud this long after the laptop got it is missing
CLOUD_MAX_WAIT_S = 600.0  # give up if no alert at all arrives in this long


def results_folder(day: date | None = None, base: Path | None = None) -> Path:
    return (base or ROOT / "docs" / "results") / f"{(day or date.today()).isoformat()}-{FOLDER_SUFFIX}"


# --- listening ---------------------------------------------------------------


@dataclass
class Reading:
    ts: int  # unit clock
    addr: str
    rssi: int
    rx: float  # corrected laptop clock when the message arrived


@dataclass
class Detection:
    rx: float
    p: dict


class Hub:
    """Everything the broker has said since it was created, with arrival times."""

    def __init__(self, offset_ms: float = 0.0, now: Callable[[], float] = time.time):
        self.offset_ms = offset_ms  # NTP time minus laptop time
        self._now = now
        self._lock = threading.Lock()
        self.ble: list[Reading] = []
        self.ble_batches: list[tuple[float, set[int]]] = []  # rx, reading ts values
        self.detections: list[Detection] = []
        self.acks: list[dict] = []
        self.spectrum: list[tuple[float, dict]] = []
        self.status: tuple[float, dict] | None = None
        self.status_times: list[float] = []
        self.presence: tuple[float, dict] | None = None
        self.rejected = 0

    def clock_ms(self) -> float:
        """Now, in ms since epoch, corrected by the NTP offset."""
        return self._now() * 1000 + self.offset_ms

    def handle(self, topic: str, raw: bytes) -> None:
        rx = self.clock_ms()
        try:
            if topic.startswith(contract.DASHBOARD_ROOT + "/"):
                payload = contract.validate_dashboard(topic, json.loads(raw))
                with self._lock:
                    if topic == contract.ACK_TOPIC:
                        # The browser stamps these with the laptop clock.
                        payload = {**payload, "rx_ts": payload["rx_ts"] + self.offset_ms,
                                   "shown_ts": payload["shown_ts"] + self.offset_ms}
                        self.acks.append(payload)
                    else:
                        self.presence = (rx, payload)
                return
            node, kind = contract.parse_topic(topic)
            payload = contract.validate(kind, json.loads(raw), node)
        except ValueError:
            with self._lock:
                self.rejected += 1
            return
        with self._lock:
            if kind == "ble":
                for r in payload["readings"]:
                    self.ble.append(Reading(r["ts"], r["addr"], r["rssi"], rx))
                self.ble_batches.append((rx, {r["ts"] for r in payload["readings"]}))
            elif kind == "detection":
                self.detections.append(Detection(rx, payload))
            elif kind == "spectrum":
                self.spectrum.append((rx, payload))
            elif kind == "status":
                self.status = (rx, payload)
                self.status_times.append(rx)

    # queries
    def snapshot(self):
        with self._lock:
            return list(self.ble), list(self.detections), list(self.acks)

    def addrs_since(self, since_ms: float) -> set[str]:
        ble, _, _ = self.snapshot()
        return {r.addr for r in ble if r.rx >= since_ms}

    def status_age_s(self) -> float | None:
        with self._lock:
            st = self.status
        return None if st is None else (self.clock_ms() - st[0]) / 1000

    def batch_rx_for(self, ts: int) -> float | None:
        """When the message holding the reading with this ts arrived."""
        with self._lock:
            for rx, stamps in reversed(self.ble_batches):
                if ts in stamps:
                    return rx
        return None


def sleep_until(cond: Callable[[], object], timeout_s: float, step: float = 0.05):
    """The first truthy value of cond(), or None after timeout_s."""
    end = time.monotonic() + timeout_s
    while True:
        v = cond()
        if v:
            return v
        if time.monotonic() >= end:
            return None
        time.sleep(step)


# --- the screen --------------------------------------------------------------


def beep(kind: str) -> None:
    try:
        import winsound

        tones = {"on": [(1200, 250), (1600, 250)], "off": [(600, 400)], "done": [(900, 150)] * 3, "warn": [(300, 600)]}
        for freq, ms in tones.get(kind, []):
            winsound.Beep(freq, ms)
    except Exception:  # not Windows, or no sound device
        print("\a", end="", flush=True)


def banner(text: str, kind: str | None = None) -> None:
    line = "=" * (len(text) + 6)
    print(f"\n{line}\n== {text} ==\n{line}", flush=True)
    if kind:
        beep(kind)


def say(text: str = "") -> None:
    print(text, flush=True)


# --- preflight ---------------------------------------------------------------


@dataclass
class Preflight:
    ok: bool
    problems: list[str]
    fw: str
    offset_ms: float | None
    detail: list[str]


def preflight(hub: Hub, cfg: Config, need_dashboard: bool, ntp_server: str = ntp.DEFAULT_SERVER) -> Preflight:
    """The unit is online, both radios work, the detector runs (and the dashboard is open)."""
    problems: list[str] = []
    detail: list[str] = []
    # The clock first: every arrival time below is corrected by this offset.
    check = ntp.check_clock(ntp_server)
    if check.offset_ms is None:
        problems.append(f"Cannot read NTP from {ntp_server} ({check.error}): the phone hotspot needs mobile data.")
    elif abs(check.offset_ms) > MAX_OFFSET_MS:
        problems.append(f"Laptop clock is {check.offset_ms:+.0f} ms off NTP. {ntp.SYNC_HELP}")
    else:
        hub.offset_ms = check.offset_ms
        detail.append(f"laptop clock {check.describe()} (corrected in every number)")
    st = sleep_until(lambda: hub.status, 15)
    fw = "unknown"
    if st is None or (hub.status_age_s() or 0) > ONLINE_S:
        problems.append("The unit is offline: no status message. Check its power, the hotspot (2.4 GHz) and that the laptop is on the same hotspot.")
    else:
        fw = hub.status[1]["fw"]
        detail.append(f"unit online, firmware {fw}, Wi-Fi {hub.status[1]['wifi_rssi']} dBm")
        t0 = hub.clock_ms()
        ble_ok = sleep_until(lambda: any(r.rx >= t0 for r in hub.snapshot()[0]), 12)
        if ble_ok:
            detail.append("BLE scanner: readings arriving (hash self-check passed)")
        else:
            problems.append("BLE scanner: no readings in 12 s. The hash self-check may have failed (HASH_SALT) or no device is advertising nearby.")
        spec = sleep_until(lambda: [s for s in hub.spectrum if s[0] >= t0 and s[1]["sweeps"] > 0], 15)
        if spec:
            hits = sum(spec[-1][1]["hits"])
            detail.append(f"nRF24L01: spectrum sweeps arriving ({spec[-1][1]['sweeps']} sweeps, {hits} hits in the last window)")
        else:
            problems.append("nRF24L01: no spectrum messages. Its self-check failed: check wiring and power (adapter on VBUS).")
    records = procs.load_run()
    if not any(r["name"] == "detector" and procs.is_running(r) for r in records):
        problems.append("The detector is not running. Run: python -m invigil stop, then python -m invigil start")
    elif not models_present():
        problems.append("No models in ml/models. Train them: python -m ml.train")
    else:
        detail.append("detector running")
    if need_dashboard:
        def shown():
            return hub.presence and hub.clock_ms() - hub.presence[0] < 6000 and hub.presence[1]["visible"]

        pr = sleep_until(shown, 6)
        if not pr and hub.presence and hub.clock_ms() - hub.presence[0] < 6000:
            banner("click the DASHBOARD tab so it is in front and not covered (90 s)", "warn")
            pr = sleep_until(shown, 90)
        if pr:
            detail.append(f"dashboard open on '{hub.presence[1]['page']}' and visible")
        else:
            problems.append(
                "The dashboard is not open and visible. In its window: Settings, enter the MQTT password, "
                "source Live, then go to Live and keep that window in front."
            )
    return Preflight(not problems, problems, fw, check.offset_ms, detail)


def require_preflight(hub: Hub, cfg: Config, need_dashboard: bool) -> Preflight:
    say("Checking the unit, the radios, the detector and the clock ...")
    pf = preflight(hub, cfg, need_dashboard)
    for d in pf.detail:
        say(f"  ok   {d}")
    for p in pf.problems:
        say(f"  FAIL {p}")
    if not pf.ok:
        beep("warn")
        raise SystemExit("\nFix the line(s) marked FAIL, then run the same command again.")
    return pf


def start_run(folder: Path, test: str, pf: Preflight, cfg: Config) -> str:
    runs = testreport.read(folder, "runs")
    run = f"R{len(runs) + 1}"
    testreport.append(folder, "runs", {
        "run": run, "test": test, "started": datetime.now().strftime("%Y-%m-%d %H:%M:%S"), "fw": pf.fw,
        "clock_offset_ms": None if pf.offset_ms is None else round(pf.offset_ms), "min_rssi": cfg.min_rssi,
        "whitelisted": len(cfg.allowed),
    })
    return run


# --- response and latency (DR1, DR4) --------------------------------------------


def mode(values: list):
    return Counter(values).most_common(1)[0][0] if values else None


def wait_quiet(hub: Hub, addrs: set[str], quiet_s: float = 12.0, timeout_s: float = 300.0) -> None:
    """Block until none of addrs has been heard for quiet_s, so the next trial starts from a silent device."""
    if not addrs:
        return
    end = time.monotonic() + timeout_s
    nagged = time.monotonic()
    while time.monotonic() < end:
        if not hub.addrs_since(hub.clock_ms() - quiet_s * 1000) & addrs:
            return
        if time.monotonic() - nagged > 20:
            banner("the test device is still advertising: switch its Bluetooth OFF", "off")
            nagged = time.monotonic()
        time.sleep(0.5)


def response_trial(hub: Hub, cfg: Config, trial: int, trials: int, used: set[str] | None = None) -> dict:
    wait_quiet(hub, used or set())
    t_prompt = hub.clock_ms()
    baseline = hub.addrs_since(t_prompt - BASELINE_S * 1000)
    banner(f"TRIAL {trial}/{trials}: turn the device ON now (Bluetooth, or the nRF advertiser)", "on")

    def first_det():
        _, dets, _ = hub.snapshot()
        for d in dets:
            p = d.p
            if d.rx >= t_prompt and p["addr"] not in baseline and p["type"] != "allowed":
                return d
        return None

    det = sleep_until(first_det, RESPONSE_TIMEOUT_S)
    row = {"trial": trial, "detected": False}
    if det is None:
        say("  no alert within 60 s: trial failed")
        banner("turn the device OFF now", "off")
        time.sleep(CLEAR_QUIET_S)
        return row
    p = det.p
    addr = p["addr"]
    ble, _, _ = hub.snapshot()
    mine = sorted(r.ts for r in ble if r.addr == addr and r.rx >= t_prompt)
    first_ts = mine[0]
    # The dashboard draws at most every 250 ms, so it can skip a detection and
    # acknowledge the next one. The first ack at or after this detection says when the alert was on screen.
    ack = sleep_until(lambda: next((a for a in hub.snapshot()[2] if a["addr"] == addr and a["ts"] >= p["ts"]), None), ACK_WAIT_S)
    batch_rx = hub.batch_rx_for(p["ts"])
    row.update({
        "detected": True, "addr": addr, "type": p["type"], "type_conf": p["type_conf"], "band": p["band"],
        "band_conf": p["band_conf"], "rssi": p["rssi"],
        "transport_s": None if batch_rx is None else (batch_rx - first_ts) / 1000,
        "detector_s": None if batch_rx is None else (det.rx - batch_rx) / 1000,
    })
    if ack is not None:
        shown = ack["shown_ts"]
        row.update({
            "response_s": (shown - first_ts) / 1000,
            "dashboard_s": (shown - det.rx) / 1000,
            "alert_latency_s": (shown - ack["ts"]) / 1000,
        })
        say(f"  alert on screen: type {p['type']}, {p['band']}, response {row['response_s']:.2f} s, latency {row['alert_latency_s']:.2f} s")
    else:
        # Without the dashboard's ack the response is only measured as far as the detection.
        row["response_s"] = (det.rx - first_ts) / 1000
        say(f"  detection received after {row['response_s']:.2f} s but the dashboard did not confirm it drew the alert")

    banner("turn the device OFF now", "off")

    def cleared():
        ble2, dets2, _ = hub.snapshot()
        last_det = max((d.rx for d in dets2 if d.p["addr"] == addr), default=None)
        last_read = max((r.rx for r in ble2 if r.addr == addr), default=None)
        newest = max(x for x in (last_det, last_read) if x is not None)
        return (last_det, ble2) if hub.clock_ms() - newest > CLEAR_QUIET_S * 1000 else None

    done = sleep_until(cleared, 90)
    if done:
        last_det, ble2 = done
        last_ts = max(r.ts for r in ble2 if r.addr == addr)
        row["clear_s"] = (last_det - last_ts) / 1000 if last_det else None
        say(f"  cleared {row['clear_s'] or 0:.1f} s after the last advertisement")
    else:
        say("  the device kept advertising for 90 s after the OFF prompt")
    return row


def run_response(hub: Hub, cfg: Config, folder: Path, trials: int = TRIALS) -> Path:
    say("Put the dashboard window and this window side by side, both visible.")
    input("Press Enter when the phone is 0.5 m from the unit with Bluetooth OFF, and you are ready: ")
    pf = require_preflight(hub, cfg, need_dashboard=True)
    run = start_run(folder, "response", pf, cfg)
    say(f"\nResponse and latency test {run}: {trials} trials. Test device 0.5 m from the unit, Bluetooth OFF to start.")
    say("Do only what the banners say.")
    time.sleep(3)
    used: set[str] = set()
    for i in range(1, trials + 1):
        row = response_trial(hub, cfg, i, trials, used)
        if row.get("addr"):
            used.add(row["addr"])
        testreport.append(folder, "response", {"run": run, **row})
        testreport.write_report(folder)
        if i < trials:
            say(f"  next trial in {GAP_BETWEEN_TRIALS_S:.0f} s (leave the device off)")
            time.sleep(GAP_BETWEEN_TRIALS_S)
    banner("RESPONSE TEST DONE", "done")
    return testreport.write_report(folder)


# --- range (DR6) ---------------------------------------------------------------


def run_range(hub: Hub, cfg: Config, folder: Path, name: str, distances=RANGE_DISTANCES,
              tries: int = RANGE_TRIES, try_s: float = RANGE_TRY_S) -> Path:
    pf = require_preflight(hub, cfg, need_dashboard=False)
    run = start_run(folder, f"range: {name}", pf, cfg)
    banner(f"RANGE TEST ({name}): turn the device OFF", "off")
    time.sleep(BASELINE_S + 2)
    t_on = hub.clock_ms()
    baseline = hub.addrs_since(t_on - BASELINE_S * 1000)
    banner(f"turn the {name} ON and hold it 0.5 m from the unit", "on")

    def learned():
        # The device is held 0.5 m from the unit, so it is the strongest new one, not the most talkative.
        ble, _, _ = hub.snapshot()
        by: dict[str, list[int]] = {}
        for r in ble:
            if r.rx >= t_on and r.addr not in baseline and r.addr not in cfg.allowed:
                by.setdefault(r.addr, []).append(r.rssi)
        ranked = sorted(((statistics.median(v), a) for a, v in by.items() if len(v) >= 4), reverse=True)
        return [ranked[0][1]] if ranked and time.monotonic() - started >= 12 else []

    started = time.monotonic()
    found = sleep_until(learned, 60)
    if not found:
        raise SystemExit("The unit never heard a new device. Is Bluetooth on and advertising? Run the range test again.")
    me = {found[0]}
    ble0, _, _ = hub.snapshot()
    rs = [r.rssi for r in ble0 if r.addr == found[0] and r.rx >= t_on]
    say(f"  test device is {found[0]} (hashed), median {statistics.median(rs):.0f} dBm at 0.5 m. Leave it on for the rest of the test.")
    if statistics.median(rs) < -75:
        say("  WARNING: that is weak for 0.5 m. Is this the phone? Ctrl-C and start again if not.")
    for d in distances:
        banner(f"move the {name} to {d:g} m and leave it there. Starting in {RANGE_SETTLE_S:.0f} s", "on")
        time.sleep(RANGE_SETTLE_S)
        for t in range(1, tries + 1):
            t0 = hub.clock_ms()
            time.sleep(try_s)
            t1 = hub.clock_ms()
            ble, dets, _ = hub.snapshot()
            heard = [r for r in ble if t0 <= r.ts < t1]
            mine = [r for r in heard if r.addr in me]
            others = {r.addr for r in heard if r.addr not in me and r.addr not in baseline}
            hits = [x for x in dets if t0 <= x.rx < t1 and x.p["addr"] in me and x.p["type"] != "allowed"]
            row = {
                "run": run, "distance_m": d, "trial": t, "detected": bool(hits), "addr": found[0],
                "type": mode([h.p["type"] for h in hits]), "band": mode([h.p["band"] for h in hits]),
                "near_share": (sum(1 for h in hits if h.p["band"] == "near") / len(hits)) if hits else None,
                "detections": len(hits),
                "median_rssi": statistics.median(r.rssi for r in mine) if mine else None,
                "readings": len(mine), "ble_readings_all": len(heard), "other_devices": len(others),
                "first_detection_s": (hits[0].rx - t0) / 1000 if hits else None,
            }
            testreport.append(folder, "range", row)
            say(f"  {d:g} m try {t}/{tries}: {'DETECTED' if hits else 'missed'} ({len(mine)} readings"
                + (f", {row['median_rssi']:.0f} dBm" if mine else "") + ")")
        testreport.write_report(folder)
    banner("RANGE TEST DONE", "done")
    say(f"Test device hash for the whitelist: {found[0]}")
    return testreport.write_report(folder)


# --- false alarms (DR5) --------------------------------------------------------


def run_falsealarm(hub: Hub, cfg: Config, folder: Path, minutes: float = FALSEALARM_MINUTES,
                   leave_s: float = 90.0) -> Path:
    pf = require_preflight(hub, cfg, need_dashboard=False)
    run = start_run(folder, "falsealarm", pf, cfg)
    banner("FALSE ALARM TEST: take every phone and earbud out, or switch their Bluetooth OFF", "warn")
    say("The hotspot phone stays, with Bluetooth OFF. Only whitelisted devices may stay on.")
    say(f"Leave the room now. The {minutes:g} minutes start in {leave_s:.0f} s. Do not come back before they end.")
    time.sleep(leave_s)
    banner(f"{minutes:g} MINUTES STARTED. Come back when this window says DONE.", "on")

    started = datetime.now()
    t0 = hub.clock_ms()
    t_start = time.monotonic()
    end = t_start + minutes * 60
    seen: set[str] = set()
    alerts = 0
    offline_s = 0.0
    last_tick = t_start
    last_minute = -1
    stopped_early = False
    try:
        while time.monotonic() < end:
            time.sleep(1)
            now = time.monotonic()
            age = hub.status_age_s()
            online = age is not None and age <= ONLINE_S
            if not online:
                offline_s += now - last_tick
            last_tick = now
            _, dets, _ = hub.snapshot()
            for d in dets:
                p = d.p
                key = p["addr"]
                if d.rx < t0 or p["type"] == "allowed" or key in seen:
                    continue
                seen.add(key)
                alerts += 1
                elapsed = (d.rx - t0) / 1000
                testreport.append(folder, "falsealarm_alerts", {
                    "run": run, "time": datetime.now().strftime("%H:%M:%S"), "elapsed_s": round(elapsed),
                    "addr": key, "type": p["type"], "type_conf": p["type_conf"], "band": p["band"], "rssi": p["rssi"],
                })
                say(f"  ALERT {alerts}: {p['type']} {key} at minute {elapsed / 60:.1f}, {p['rssi']} dBm")
            minute = int((now - t_start) // 60)
            if minute != last_minute and minute % 5 == 0:
                last_minute = minute
                say(f"  minute {minute}/{minutes:g}: {alerts} alert(s), unit {'online' if online else 'OFFLINE'}")
    except KeyboardInterrupt:
        stopped_early = True
    ran_min = (hub.clock_ms() - t0) / 60000
    ble, _, _ = hub.snapshot()
    mine = [r for r in ble if r.rx >= t0]
    testreport.append(folder, "falsealarm", {
        "run": run, "started": started.strftime("%Y-%m-%d %H:%M:%S"), "planned_min": minutes, "minutes": round(ran_min, 1),
        "alerts": alerts, "alerts_per_hour": alerts / (ran_min / 60) if ran_min > 0 else None,
        "ble_readings": len(mine), "devices_heard": len({r.addr for r in mine}),
        "offline_s": round(offline_s), "stopped_early": stopped_early,
    })
    banner(f"DONE: {alerts} alert(s) in {ran_min:.1f} minutes. You can come back.", "done")
    return testreport.write_report(folder)


# --- alerts to the cloud --------------------------------------------------------


def connect_cloud(cloud, on_message) -> tuple[mqtt.Client, threading.Event, list[str]]:
    """Subscribe to the alerts on the cloud broker, over TLS, in the background."""
    ready = threading.Event()
    errors: list[str] = []

    def on_connect(client, userdata, flags, reason_code, properties):
        if reason_code.is_failure:
            errors.append(str(reason_code))
            return
        client.subscribe(broker.BRIDGE_TOPIC, qos=1)
        ready.set()

    client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, client_id=f"invigil-cloudtest-{os.getpid()}")
    client.username_pw_set(cloud.username, cloud.password)
    client.tls_set(ca_certs=broker.ca_file(cloud), tls_version=ssl.PROTOCOL_TLS_CLIENT)
    client.on_connect = on_connect
    client.on_message = lambda c, u, msg: on_message(msg.topic, msg.payload)
    client.reconnect_delay_set(min_delay=1, max_delay=5)
    client.connect_async(cloud.host, cloud.port, keepalive=30)
    client.loop_start()
    return client, ready, errors


def probe_cloud(cloud, timeout: float = 8.0) -> str:
    """Why the cloud broker cannot be reached, in words: the name, the port or TLS.

    paho reports a failed TLS handshake only in its log, so this opens the
    connection once more by hand to say what went wrong.
    """
    try:
        sock = socket.create_connection((cloud.host, cloud.port), timeout=timeout)
    except socket.gaierror:
        return f"the name {cloud.host} was not found; check host in [cloud] and the internet"
    except OSError as e:
        return f"no connection to port {cloud.port} ({e.strerror or e}); check port in [cloud], or a firewall"
    ctx = ssl.create_default_context(cafile=broker.ca_file(cloud))
    try:
        with ctx.wrap_socket(sock, server_hostname=cloud.host):
            return "TLS works, so the broker refused the login; check username and password in [cloud]"
    except ssl.SSLCertVerificationError as e:
        return f"the broker's TLS certificate was not trusted ({e.verify_message}); set cafile in [cloud]"
    except (ssl.SSLError, OSError) as e:
        return f"TLS failed ({e})"
    finally:
        sock.close()


# The address of the cloud check's message: not a real device, and of type allowed,
# so the dashboard raises no alert for it.
CHECK_ADDR = "000000000000"


def check_payload(ts: int, node: str = "N1") -> dict:
    return {"ts": ts, "node": node, "addr": CHECK_ADDR, "type": "allowed", "type_conf": 1.0,
            "band": "not_near", "band_conf": 1.0, "rssi": -100}


def run_cloud_check(local, cfg: Config, tries: int = 3, timeout_s: float = 10.0) -> bool:
    """Is the cloud bridge working? Needs no unit: publishes a check message on the
    laptop's broker and waits for it to come back from the cloud broker."""
    if not cfg.cloud.enabled:
        raise SystemExit("No cloud broker in server/config.toml [cloud]. See docs/setup.md (Cloud bridge).")
    back: dict[int, float] = {}
    got = threading.Event()

    def on_cloud(topic: str, raw: bytes) -> None:
        try:
            p = json.loads(raw)
        except ValueError:
            return
        if isinstance(p, dict) and p.get("addr") == CHECK_ADDR and isinstance(p.get("ts"), int):
            back.setdefault(p["ts"], time.time() * 1000)
            got.set()

    client, ready, errors = connect_cloud(cfg.cloud, on_cloud)
    try:
        if not ready.wait(15):
            reason = (f"the broker refused the login ({errors[0]}); check username and password in [cloud]"
                      if errors else probe_cloud(cfg.cloud))
            say(f"  FAIL cloud broker {cfg.cloud.host}:{cfg.cloud.port}: {reason}")
            return False
        say(f"  ok   cloud broker {cfg.cloud.host}:{cfg.cloud.port} (TLS), subscribed to {broker.BRIDGE_TOPIC}")
        ok = 0
        for i in range(1, tries + 1):
            got.clear()
            ts = int(time.time() * 1000)
            local.publish(contract.topic("N1", "detection"), contract.encode(check_payload(ts)), qos=1)
            if got.wait(timeout_s) and ts in back:
                ok += 1
                say(f"  ok   check {i}: back from the cloud in {(back[ts] - ts) / 1000:.2f} s")
            else:
                say(f"  FAIL check {i}: not back from the cloud in {timeout_s:.0f} s")
            time.sleep(0.5)
        if ok == tries:
            banner(f"CLOUD BRIDGE WORKS: {ok} of {tries} checks came back.", "done")
        else:
            say("The cloud broker answers, but the bridge did not deliver every check. Was invigil start run")
            say("after [cloud] was filled in? It must print 'Cloud bridge on'. Its log is .invigil/logs/mosquitto.log.")
        return ok == tries
    finally:
        monitor.close(client)


def cloud_rows(local: list[Detection], back: dict, now_ms: float, missing_ms: float = CLOUD_MISSING_S * 1000) -> list[dict]:
    """One row per alert the laptop published (allowed devices raise none): when it
    reached the laptop and when it came back from the cloud. back maps (node, addr,
    ts) to the arrival time of the cloud's copy. An alert still in flight is left out
    until it comes back or is missing_ms old. All times are on the corrected clock."""
    rows = []
    seen: set[tuple] = set()
    for d in sorted(local, key=lambda d: d.rx):
        p = d.p
        if p["type"] == "allowed":
            continue
        key = (p["node"], p["addr"], p["ts"])
        # The detector repeats a device every second from its newest reading, so one
        # reading can be in several alerts. Only the first is timed: the cloud's first
        # copy of that reading is the copy of the first alert.
        if key in seen:
            continue
        seen.add(key)
        rx = back.get(key)
        if rx is None and now_ms - d.rx < missing_ms:
            continue
        rows.append({
            "node": p["node"], "addr": p["addr"], "type": p["type"], "band": p["band"],
            "received": rx is not None,
            "local_s": (d.rx - p["ts"]) / 1000,
            "cloud_back_s": None if rx is None else (rx - d.rx) / 1000,
            "unit_to_cloud_s": None if rx is None else (rx - p["ts"]) / 1000,
        })
    return rows


def run_cloud(hub: Hub, cfg: Config, folder: Path, alerts: int = CLOUD_ALERTS) -> Path:
    if not cfg.cloud.enabled:
        raise SystemExit("No cloud broker in server/config.toml [cloud]. See docs/setup.md (Cloud bridge).")
    pf = require_preflight(hub, cfg, need_dashboard=False)
    back: dict = {}
    lock = threading.Lock()

    def on_cloud(topic: str, raw: bytes) -> None:
        rx = hub.clock_ms()
        try:
            node, kind = contract.parse_topic(topic)
            p = contract.validate(kind, json.loads(raw), node)
        except ValueError:
            return
        with lock:
            back.setdefault((p["node"], p["addr"], p["ts"]), rx)

    client, ready, errors = connect_cloud(cfg.cloud, on_cloud)
    try:
        if not ready.wait(15):
            reason = errors[0] if errors else probe_cloud(cfg.cloud)
            raise SystemExit(f"Cannot reach the cloud broker {cfg.cloud.host}:{cfg.cloud.port}: {reason}.")
        say(f"  ok   cloud broker {cfg.cloud.host}:{cfg.cloud.port} (TLS), subscribed to {broker.BRIDGE_TOPIC}")
        run = start_run(folder, "cloud", pf, cfg)
        banner("CLOUD TEST: switch a banned device ON next to the unit and leave it on", "on")
        say(f"Waiting for {alerts} alerts to come back from the cloud. Ctrl+C stops early.")
        t0 = hub.clock_ms()
        rows: list[dict] = []
        shown = 0
        try:
            while len(rows) < alerts:
                time.sleep(0.5)
                _, dets, _ = hub.snapshot()
                with lock:
                    seen = dict(back)
                rows = cloud_rows([d for d in dets if d.rx >= t0], seen, hub.clock_ms())
                for r in rows[shown:alerts]:
                    shown += 1
                    got = f"back in {r['cloud_back_s']:.2f} s" if r["received"] else "MISSING"
                    say(f"  alert {shown}/{alerts}: {r['type']} {r['addr']} {got}")
                if not rows and hub.clock_ms() - t0 > CLOUD_MAX_WAIT_S * 1000:
                    say("  No alert in 10 minutes: is a banned device on and near the unit?")
                    break
        except KeyboardInterrupt:
            pass
        for i, r in enumerate(rows[:alerts], 1):
            testreport.append(folder, "cloud", {"run": run, "alert": i, **r})
        received = sum(1 for r in rows[:alerts] if r["received"])
        banner(f"DONE: {received} of {min(len(rows), alerts)} alerts came back from the cloud.", "done")
        return testreport.write_report(folder)
    finally:
        monitor.close(client)


# --- whitelist ---------------------------------------------------------------


HASH_RE = re.compile(r"[0-9a-f]{12}")


def add_to_whitelist(hashes: list[str], path: Path = DEFAULT_PATH) -> list[str]:
    """Add hashed addresses to [whitelist] allowed in server/config.toml. Returns the new full list."""
    bad = [h for h in hashes if not HASH_RE.fullmatch(h)]
    if bad:
        raise ValueError(f"not 12-char lowercase hex hashes: {bad}")
    text = path.read_text(encoding="utf-8")
    m = re.search(r"^allowed\s*=\s*\[(.*?)\]", text, re.S | re.M)
    current = re.findall(r"[0-9a-f]{12}", m.group(1)) if m else []
    merged = current + [h for h in hashes if h not in current]
    line = "allowed = [" + ", ".join(f'"{h}"' for h in merged) + "]"
    if m:
        text = text[: m.start()] + line + text[m.end():]
    elif re.search(r"^\[whitelist\]", text, re.M):
        text = re.sub(r"^\[whitelist\]\s*$", "[whitelist]\n" + line, text, count=1, flags=re.M)
    else:
        text = text.rstrip() + "\n\n[whitelist]\n" + line + "\n"
    path.write_text(text, encoding="utf-8")
    return merged


def restart_detector() -> str:
    """Stop the detector the launcher started (by PID) and start it again, so it reads the whitelist."""
    records = procs.load_run()
    old = next((r for r in records if r["name"] == "detector"), None)
    if old is not None:
        procs.stop(old)
    records = [r for r in records if r["name"] != "detector"]
    new = procs.spawn("detector", [sys.executable, "-m", "server.detector"])
    records.append(new)
    procs.save_run(records)
    return f"detector restarted (PID {new['pid']})"


def run_whitelist_list(hub: Hub, seconds: float = 15.0) -> None:
    """Print the devices heard, strongest first, so a hash can be picked for the whitelist."""
    say(f"Listening {seconds:.0f} s ...")
    time.sleep(seconds)
    ble, _, _ = hub.snapshot()
    by: dict[str, list[int]] = {}
    for r in ble:
        by.setdefault(r.addr, []).append(r.rssi)
    say(f"{'hash':<14}{'readings':>9}{'median dBm':>12}")
    for addr, v in sorted(by.items(), key=lambda kv: -statistics.median(kv[1]))[:12]:
        say(f"{addr:<14}{len(v):>9}{statistics.median(v):>12.0f}")


def run_whitelist_learn(hub: Hub, cfg: Config, label: str) -> list[str]:
    """Find the hash of one device by switching its Bluetooth OFF then ON, and return it."""
    banner(f"WHITELIST {label}: switch its Bluetooth OFF", "off")
    time.sleep(BASELINE_S + 2)
    t_on = hub.clock_ms()
    baseline = hub.addrs_since(t_on - BASELINE_S * 1000)
    banner(f"switch the {label}'s Bluetooth ON and keep it under 1 m from the unit", "on")

    def found():
        ble, _, _ = hub.snapshot()
        counts = Counter(r.addr for r in ble if r.rx >= t_on and r.addr not in baseline)
        return [a for a, n in counts.most_common() if n >= 3][:1]

    got = sleep_until(found, 60)
    if not got:
        raise SystemExit(f"The unit heard no new device. The {label} may not advertise while it is not pairing.")
    say(f"  {label}: {got[0]}")
    return got


def make_hub(cfg: Config) -> tuple[Hub, object]:
    hub = Hub()
    client, ready, errors = monitor.connect(
        cfg, hub.handle, "livetest", topics=(contract.SUBSCRIPTION, f"{contract.DASHBOARD_ROOT}/+")
    )
    if not ready.wait(8):
        monitor.close(client)
        reason = errors[0] if errors else f"no answer from {cfg.host}:{cfg.port}"
        raise SystemExit(f"Cannot reach the broker ({reason}). Run: python -m invigil start")
    return hub, client
