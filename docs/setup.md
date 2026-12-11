# Setup and operation

How to install the laptop tools, run them with fake data, connect the real unit, and read what the logger writes. Run every command from the repo root.

The server folder has two tools:

- **Logger** (`server/logger.py`): subscribes to the unit's topics and saves each valid reading to CSV.
- **Fake publisher** (`server/fake_publisher.py`): pretends to be the sensor unit (N1) and publishes readings that follow the [MQTT contract](contract.md). Use it to work on the logger, dashboard and ML pipeline before the hardware is ready.

## One-time setup

1. Install Python 3.11 or newer and [Mosquitto](https://mosquitto.org/download/). On Windows, the installer puts Mosquitto in `C:\Program Files\mosquitto` but does not add it to the PATH. Add that folder to the PATH so the `mosquitto`, `mosquitto_sub` and `mosquitto_passwd` commands below work.
2. Create a virtual environment and install the dependencies (Windows PowerShell):

   ```powershell
   python -m venv .venv
   .venv\Scripts\Activate.ps1
   pip install -r requirements.txt
   ```

   On Linux or macOS, use `python3 -m venv .venv` and activate with `source .venv/bin/activate`.
3. Create your config file from the template, then fill it in:

   ```powershell
   Copy-Item server\config.toml.example server\config.toml
   ```

   On Linux or macOS: `cp server/config.toml.example server/config.toml`.

   `server/config.toml` is gitignored because it holds the MQTT password and the hash salt. Without it, both tools connect to `localhost:1883` with no login, and the fake publisher picks a random salt for each run.

## Try it with fake data (no hardware needed)

You need a broker on `localhost:1883`. On Windows, the Mosquitto installer adds a service that already runs one, so you can skip to step 1. Otherwise, start one in its own terminal with `mosquitto -v`.

1. In terminal 1, start the logger. The session name becomes part of the output folder name:

   ```powershell
   python -m server.logger --session fake-test
   ```

2. In terminal 2, start the fake unit:

   ```powershell
   python -m server.fake_publisher
   ```

The fake publisher prints the ground truth for the run: each fake device's hashed address, its type, near or not near, and its distance from the unit. Every 10 seconds the logger prints how many messages it got from the unit, the latency, and how many messages it rejected. Press Ctrl+C in each terminal to stop.

Useful options (add `--help` to either command to see all of them):

| Command | Option | What it does |
| --- | --- | --- |
| logger | `--session NAME` | Output folder is `data/raw/<date>-NAME/`. Reusing a name appends to it. |
| logger | `--out DIR` | Write somewhere other than `data/raw/` |
| both | `--host`, `--port` | Override the broker address from the config |
| fake | `--duration 60` | Stop after 60 seconds |
| fake | `--seed 1` | Same fake devices and readings every run |
| fake | `--scan-ms`, `--send-ms`, `--sweeps` | Change the scan and send window timing |

To watch the raw messages on the broker, run `mosquitto_sub -t "invigil/#" -v`.

**The fake data has the right shape, not the right physics.** The distances, signal strengths, and device behavior in `server/fake_publisher.py` are placeholders marked as guesses. Replace them with calibration results, and never train the final models on fake data.

## Using the real unit

The unit connects to the laptop over Wi-Fi, so the broker must listen on the network and require a password. The Windows Mosquitto service only listens on localhost, so stop it first (in a terminal run as administrator: `net stop mosquitto`). Then:

1. Create the password file (gitignored). It asks for a password:

   ```powershell
   mosquitto_passwd -c server/mosquitto.passwd invigil
   ```

2. Start the broker with the project config:

   ```powershell
   mosquitto -c server/mosquitto.conf -v
   ```

   The config opens two listeners: plain MQTT on port 1883 for the unit and the Python tools, and WebSockets on port 9001 for the [dashboard](../README.md#dashboard), because a browser cannot open a plain MQTT socket. The same login applies to both.

3. Put the same username and password in `server/config.toml` and in the firmware secrets. The unit finds the laptop by itself through the launcher's beacon (see [Finding the broker](firmware.md#finding-the-broker)), so its IP address is not needed. Without the launcher, set `MQTT_HOST` in the firmware secrets to the laptop's IP address (find it with `ipconfig`, or `ip addr` on Linux).
4. If Windows Firewall asks, allow Mosquitto on private networks.
5. Start the logger as above.

## The launcher: everything from one command

Once the one-time setup and the broker setup above are done, the launcher starts and stops the whole laptop side. Run it from the repo root, or double-click `invigil.bat`:

```powershell
python -m invigil start
```

| Command | What it does |
| --- | --- |
| `start` | Starts Mosquitto with `server/mosquitto.conf`, the broker beacon (one UDP broadcast a second on port 18830, so the unit finds the laptop), the logger (session `live-<time>`, or `--session NAME`), the detector (if `ml/models/` has trained models) and the dashboard on `http://127.0.0.1:8080`. Waits for the unit's first status message, opens the dashboard in Live mode, then shows the status screen |
| `stop` | Stops only the processes `start` started |
| `status` | Listens for 12 s, then prints the status screen once. Starts nothing |
| `start --fake` | The same, with a fake unit (`server/fake_publisher.py`) instead of the real one, to rehearse with no hardware. Its readings are made up. Switch the real unit off first. `--fullscreen` opens the dashboard full screen |
| `demo` | The dashboard full screen for a projector, with Demo data made in the browser. Starts only the dashboard server. `--page results` or `--page how` opens another page |
| `demo --fake` | `start --fake --fullscreen`: everything, with a fake unit, in Live mode |
| `results` | Brings the newest numbers in `docs/results` to the dashboard's Results page. `start` and `demo` run it before the build |
| `test` | Guided live tests (`response`, `range`, `falsealarm`, `cloud`, `whitelist`), see below |
| `calibrate` | Guided calibration run, see below |
| `shortcut` | Puts an Invigil shortcut on the Windows desktop that runs `invigil start` |

`invigil.bat start`, `invigil.bat stop` and so on work the same way. The batch file uses `.venv` if it exists.

What `start` checks first:

- `server/config.toml` has the MQTT login and the hash salt (the beacon is signed with it), and `server/mosquitto.passwd` exists.
- Ports 1883 and 9001 are free. If the Windows Mosquitto service holds them, it says so and prints the administrator command (`net stop mosquitto`). It never stops the service itself.
- The laptop clock against `pool.ntp.org` (change it with `--ntp-server`). More than 100 ms off prints a warning, because latency (`rx_ts - ts`) compares the laptop clock with the unit's.
- The dashboard build. The first time, it asks before running `pnpm install` (needs Node.js 24 and internet). After that it rebuilds only when a dashboard file changed.

The dashboard is served locally over http because the hosted demo is HTTPS, and a browser will not open a plain `ws://` connection from an HTTPS page. The page opens with the broker URL and username filled in. Enter the MQTT password once in Settings: it is never put in the URL and is kept for that browser tab only.

The status screen refreshes every 2 s:

```
Broker       running at localhost:1883 (started by the launcher, PID 4120)
Beacon       broadcasting on UDP port 18830 (PID 4152)
Logger       data/raw/2026-10-26-live-193000 (PID 4188)
Detector     running (PID 4210)
Dashboard    http://127.0.0.1:8080/?source=live&... (PID 4236)
Unit N1      online
Last status  uptime 22m 11s, Wi-Fi RSSI -46 dBm, fw 0.1.0, 1 s ago
Readings     ble 35.2/s, spectrum 0.9/s, status 0.1/s, detection 2.0/s, rejected messages 0
Laptop clock 12 ms behind pool.ntp.org
```

The unit counts as online while a status message arrived in the last 30 s. Ctrl+C closes the screen and leaves everything running.

`start` writes each process's PID and start time to `.invigil/run.json` (gitignored), and their output to `.invigil/logs/`. `stop` checks that each PID still belongs to the process it started before it ends it, so it never touches another program. It never stops anything by name.

### Calibration

```powershell
python -m invigil calibrate
```

It asks for the device type, a name such as "earpiece A" (never a person's name), the state and the position. Then it steps through 0.5, 1, 1.5, 2, 2.5, 3 and 3.5 m. At each distance, place the device, press Enter, and do not touch anything for 60 s (`--seconds` changes it). Each step is its own session, `data/raw/<date>-calib-<type>-<name>-<distance>m/`, recorded with the logger's contract check. The broker must be running (`invigil start`).

After the first step it shows the strongest addresses and asks you to confirm which one is the test device, then follows that hash through the later steps. If the device changes its address, it asks for the new one. Each step gets a `session.json` written the same way `ml/label.py` writes it, already filled in: the type, the band (0.5 m near; 1 m and farther not_near), the name as `model`, the state, the position, `distance_m`, and `"kind": "calibration"` at the top.

To stop, type `q` when it asks you to place the device, or press Ctrl+C at any time. Progress is saved after every step in `.invigil/calibration-<type>-<name>.json`, so running calibrate again with the same type and name continues where it stopped. A step that was cut off halfway is moved aside to a folder ending in `-incomplete-<time>`, never mixed into the new recording. At the end it prints the readings and the median RSSI at each distance.

Calibration sessions have a filled-in `session.json`, so `ml.train` uses them like any other labelled session.

### The detector

`server/detector.py` turns live readings into alerts. Each time a batch of BLE readings arrives (about once a second), it takes the last 5 s of each unit's readings, the same windows the models were trained on, and publishes one `detection` message per device ([MQTT contract](contract.md#detections)): device type, and near (under 1 m) or not near. `invigil start` runs it. To run it by hand:

```powershell
python -m server.detector
```

It needs the two models in `ml/models/` (gitignored). Make them from the labelled sessions with `python -m ml.train`. Without them, `start` skips the detector and the status screen says why.

Two settings in `server/config.toml`:

```toml
[whitelist]
# Hashes of devices allowed in the hall, such as the invigilator's phone.
allowed = ["a91f03c2d4e8"]

[detector]
# Devices weaker than this median RSSI over 5 s are ignored.
min_rssi = -85
```

A whitelisted device is reported with type `allowed` and never raises an alert. Only hashes go in the whitelist, never raw addresses: the config refuses anything that is not 12 lowercase hex characters. Find a device's hash with `python -m ml.label data/raw/<session>`, or in the dashboard's alert list.

The two modes:

- **Watch mode.** The unit sits on the invigilator's desk. The dashboard lists every banned device it hears in the hall, with its type.
- **Search mode.** The invigilator carries the unit along the rows. When a banned device is under 1 m from the unit, the Live page shows a large `NEAR: <type>` banner.

### Cloud bridge (optional)

The alerts can also go to a hosted MQTT broker, so they reach the cloud. Mosquitto on the laptop forwards one topic, `invigil/node/+/detection` (hashed addresses, type, band and median RSSI; never raw readings), over TLS. Nothing comes back in, and the unit still talks only to the laptop. If the internet drops, only the bridge stops: the unit, the local broker, the detector and the dashboard keep working, and the bridge reconnects by itself.

1. Make a free [EMQX Serverless](https://www.emqx.com/en/cloud/serverless-mqtt) deployment and add one username and password in its console. It accepts MQTT over TLS on port 8883 only.
2. Put them in `server/config.toml` (gitignored, never commit it):

   ```toml
   [cloud]
   host = "<your deployment>.emqxsl.com"
   port = 8883
   username = "..."
   password = "..."
   cafile = ""   # empty: certifi's CA bundle; or the CA file from the console
   ```

3. Run `python -m invigil start`. It prints `Cloud bridge on`, and Mosquitto runs with `.invigil/mosquitto-run.conf` (gitignored, it holds the password): `server/mosquitto.conf` plus the bridge. With `host` empty, nothing leaves the laptop.

The bridge was checked on 2026-12-11 against a stand-in TLS broker (Mosquitto 2.0 with its own CA): only `invigil/node/+/detection` reached it, nothing published on it came back in, a wrong certificate or password was refused, alerts published while it was down arrived when it came back, and `invigil start --fake` with `invigil test cloud` timed 5 of 5 alerts back from it. A run against the real cloud broker is still to do.

To check the bridge without the unit, with `invigil start` running:

```powershell
python -m invigil test cloud --check
```

It subscribes to the cloud broker, publishes three check messages on the laptop's broker (address `000000000000`, type `allowed`, so the dashboard raises no alert) and waits for each to come back from the cloud. It prints `CLOUD BRIDGE WORKS` or says what failed: the host name, the port, the TLS certificate or the login.

To measure how long an alert takes to reach the cloud, run `python -m invigil test cloud` on the real unit with a banned device switched on. The test subscribes to the cloud broker too and, for each alert, records the time from the laptop to the cloud broker and back; the time to reach the broker is at most that. Results go to `docs/results/<date>-live-tests/cloud.csv` and `report.md`.

## What the logger writes

Each session folder holds three CSV files, one per message type:

| File | Columns |
| --- | --- |
| `ble.csv` | `rx_ts, ts, node, addr, rssi, mfr` |
| `spectrum.csv` | `rx_ts, ts, node, sweeps, ch000 ... ch125` |
| `status.csv` | `rx_ts, ts, node, uptime_s, wifi_rssi, fw` |

- `ts` is when the unit took the reading. `rx_ts` is when the laptop received it. Both are milliseconds since epoch, so `rx_ts - ts` is the unit-to-laptop latency (design requirement 4). The two clocks are only as close as SNTP keeps them, so check the clock offset before you report a latency result. A negative latency means the unit clock is ahead.
- Fake runs show `fw` as `0.3.0-fake` in `status.csv`.
- A session started by `invigil start` also gets `clock.json`: the laptop clock against NTP when the recording started, and again when `invigil stop` ended it. `laptop_minus_ntp_ms` is how far `rx_ts` ran ahead of real time, so subtract it from `rx_ts - ts` before you report a latency. `null` means the NTP server could not be reached.
- Files are flushed after every row, so a crash or Ctrl+C loses nothing.

Load a session with pandas:

```python
import pandas as pd
ble = pd.read_csv("data/raw/2026-09-27-fake-test/ble.csv")
```

## What the logger rejects

Every message is checked against the [MQTT contract](contract.md) by `server/contract.py`. A message that fails is counted and its reason is printed once, but it is never written to disk. The logger rejects:

- topics other than `invigil/node/N1/{ble|spectrum|status}`, or a `node` field that does not match the topic
- missing or extra fields
- `ts` before 2020, which means the unit has not synced its clock yet or sent seconds instead of milliseconds
- `addr` that is not exactly 12 lowercase hex characters (so a raw MAC like `A9:1F:03:C2:D4:E8` is refused)
- `mfr` that is not `null` or a company ID like `"0x004C"`
- `hits` that is not 126 integers between 0 and `sweeps`
- decimal numbers or `true`/`false` where an integer is expected

## Tests

```powershell
python -m pytest
```

This runs the tests in `server/` and `ml/`.

## Checking the ML pipeline

```powershell
python -m ml.synth
python -m ml.train --data data/synthetic
```

`ml.synth` writes fake sessions to `data/synthetic/` (gitignored). `ml.train` tests on held-out sessions and writes a report to `docs/results/<date>-train/`. The synthetic score only proves the code runs. Never report it. Recording the real dataset is covered in the [data collection protocol](data-protocol.md).
