<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/brand/logo/invigil-logo-dark.svg">
    <img src="docs/brand/logo/invigil-logo.svg" alt="Invigil" width="320">
  </picture>
</p>

Invigil finds hidden phones, Bluetooth earpieces and smartwatches in an exam hall by listening to the 2.4 GHz radio band, without transmitting anything.

*Every signal leaves a trace.*

Test results: every calibration and test run, with its report, plots and summary data, is in [docs/results](docs/results/).

[![CI](https://github.com/mohanvd/invigil/actions/workflows/ci.yml/badge.svg)](https://github.com/mohanvd/invigil/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)

## What it does

One sensor unit sits at the edge of a 6-seat mini exam hall. It is a Raspberry Pi Pico 2 W with an nRF24L01+PA+LNA radio, and it listens in two ways:

- **BLE scanner.** The Pico's own radio hears Bluetooth Low Energy advertisements and reads the signal strength (RSSI) and the manufacturer ID. The address is hashed on the unit.
- **Channel scanner.** The nRF24L01 sweeps 126 channels of the 2.4 GHz band and counts where it hears a carrier. Bluetooth audio shows up as scattered hits across the band because it hops between channels. Wi-Fi shows up as fixed blocks.

The unit sends its readings over Wi-Fi with MQTT to a laptop. On the laptop, two models answer two questions about each device:

1. **Device type:** phone, earpiece or smartwatch. Allowed devices (a proctor's phone) come from a whitelist of hashes.
2. **Near or not near:** is the device under 1 m from the unit?

It is used in two ways:

- **Watch mode.** The unit sits on the invigilator's desk and reports every banned device in the hall, with its type.
- **Search mode.** The invigilator carries the unit along the rows. A `NEAR` alert means a banned device is under 1 m from the unit.

There is no finer distance than near or not near. Calibration showed that the signal strength from one unit cannot tell 1.5 m from 3.5 m indoors ([report](docs/results/2026-11-22-first-model/report.md)).

```mermaid
flowchart LR
    D["Phone, earpiece or smartwatch"] -->|2.4 GHz signals| U
    subgraph U["Unit N1: Pico 2 W + nRF24L01+PA+LNA"]
        B["BLE scanner: hashed address, RSSI, manufacturer ID"]
        S["Channel scanner: hits on 126 channels"]
    end
    U -->|Wi-Fi, MQTT| M["Mosquitto broker on the laptop"]
    M --> L["Logger: checks each message, writes CSV"]
    M --> F["Detector: features per 5 s window, about once a second"]
    F --> T["Model 1: device type"]
    F --> R["Model 2: near or not near"]
    T --> A["Dashboard: alerts and hall map"]
    R --> A
```

The message formats are in the [MQTT contract](docs/contract.md).

## Status

Invigil is a Grade 12 school capstone. **The sensor unit is built and runs the firmware, and all six design requirements were met in the 2026-12-07 tests** ([live tests](docs/results/2026-12-07-live-tests/report.md), [model v2](docs/results/2026-11-23-model-v2/report.md)). The dashboard's Results page shows the same numbers.

Working on the real unit (first run 2026-10-26, see [docs/results](docs/results/)):

- **Firmware** (`firmware/`): every self-check passes on the Pico 2 W. The unit scans BLE and the 2.4 GHz band and publishes over Wi-Fi with MQTT, with nothing rejected by the contract. The BTstack address byte order is checked and correct. The timing values are still starting guesses. See [Unit firmware](docs/firmware.md).
- **Launcher** (`invigil/`): starts the broker, the logger, the detector and the dashboard with one command, and runs guided calibration.
- **Dashboard** in Live mode, reading the unit through Mosquitto.

First latency figure, with the laptop clock checked against NTP: over 10 minutes, every message from the unit reached the laptop within 1.11 s, nothing was dropped ([report](docs/results/2026-10-26-latency/report.md)). The figures from the first boot are not valid, because the laptop clock was off then.

Also working, and testable on a laptop with no hardware:

- **Logger** (`server/logger.py`): subscribes to the unit's topics, checks every message against the contract, and writes valid readings to CSV.
- **Detector** (`server/detector.py`): runs the trained models on live 5 s windows about once a second and publishes detections on MQTT. Allowed devices come from a whitelist in `server/config.toml`.
- **Fake publisher** (`server/fake_publisher.py`): stands in for the unit and publishes readings in the right format. The numbers are placeholders, not physics.
- **ML pipeline** (`ml/`): turns logged sessions into features, trains both models, and tests them on held-out sessions. It has only been run on synthetic data, which proves the code runs and nothing more.
- **Dashboard** (`dashboard/`): the web app, with a Demo source that needs no broker and a Live source that reads Mosquitto over WebSockets. Sessions only exist in Demo so far. The Results page shows the measured results from `docs/results`, and How it works explains the system for a projector. See [Dashboard](#dashboard).
- **Cloud bridge**: Mosquitto on the laptop forwards only the alerts to a cloud MQTT broker over TLS ([setup](docs/setup.md#cloud-bridge-optional)). Checked against a stand-in broker; the run against the real cloud broker is still to do.
- **Tests** for the contract, the logger, the fake publisher, the ML pipeline, the launcher and the dashboard's data layer.

Not started: the calibration runs, the real dataset, and the digital twin.

## Hardware

| Part | Quantity | Used for | Price (EGP) |
| --- | --- | --- | --- |
| Raspberry Pi Pico 2 W (RP2350 + CYW43439) | 1 | Main board, BLE scanner, Wi-Fi | 1,050 (Dev Boards Market) |
| nRF24L01+PA+LNA module with antenna | 1 | 2.4 GHz channel scanner, receive only | 220 (Makers Electronics) |
| nRF24L01 adapter board with 3.3 V regulator (AMS1117-3.3) | 1 | Powers the radio from the Pico's 5 V | 30 (Makers Electronics) |
| 100 uF 25 V electrolytic capacitor | 1 | Steadies the radio's supply | 1 |
| Breadboard (830 points) and 20 jumper wires | 1 set | Wiring | 50 |
| 1x40 male pin header | 2 | Soldered to the Pico so it plugs into the breadboard | 10 |
| Micro USB cable | 1 | Power and flashing | Owned |
| USB power bank | 1 | Power in the hall | Owned |
| **Total** | | | **About 1,361** |

Prices are store listings from October 2026, before delivery. A laptop on the same Wi-Fi network runs the broker, the logger and the models.

### Wiring

Check each pin against the Pico 2 W pinout before soldering. Physical pins are counted from pin 1 at the USB end, down the left side (1 to 20), then up the right side (21 to 40).

**Use the adapter board.** On the first hardware run, the radio wired bare to 3V3(OUT) never answered, and the same module answered at once on the adapter board ([report](docs/results/2026-10-26-first-boot/report.md)). Wire every pin by the labels printed on the board in your hand, not by a picture. Swapping VCC and GND makes the module hot within seconds: unplug at once if it warms up.

**Bare module**, wired straight to the Pico:

| nRF24L01+PA+LNA pin | Pico 2 W pin | Physical pin |
| --- | --- | --- |
| VCC | 3V3(OUT). Never 5 V | 36 |
| GND | GND | 23 |
| SCK | GP18 (SPI0) | 24 |
| MOSI | GP19 (SPI0) | 25 |
| MISO | GP16 (SPI0) | 21 |
| CSN | GP17 | 22 |
| CE | GP20 | 26 |
| IRQ | Not connected | |

Put a 100 uF 25 V capacitor across the radio's VCC and GND, close to the module.

**With the adapter board.** The radio plugs into the adapter. The adapter has its own 3.3 V regulator, so its VCC goes to VBUS, the 5 V from USB. The signal pins are the same as for the bare module.

| Adapter pin | Pico 2 W pin | Physical pin |
| --- | --- | --- |
| VCC | VBUS (5 V from USB) | 40 |
| GND | GND | 23 |
| SCK | GP18 (SPI0) | 24 |
| MOSI | GP19 (SPI0) | 25 |
| MISO | GP16 (SPI0) | 21 |
| CSN | GP17 | 22 |
| CE | GP20 | 26 |
| IRQ | Not connected | |

VBUS only has power when the Pico is powered through its USB port, which is the case with the laptop or the power bank.

## Quick start

You can run the whole laptop side with fake data and no hardware. These commands are for Windows PowerShell, run from the repo root.

1. Install [Python](https://www.python.org/downloads/) 3.11 or newer and [Mosquitto](https://mosquitto.org/download/). The Windows installer adds a Mosquitto service that runs a broker on `localhost:1883`.

2. Create a virtual environment and install the dependencies:

   ```powershell
   python -m venv .venv
   .venv\Scripts\Activate.ps1
   pip install -r requirements.txt
   ```

3. Start the logger in one terminal:

   ```powershell
   python -m server.logger --session fake-test
   ```

4. Start the fake unit in a second terminal (activate the virtual environment there too):

   ```powershell
   python -m server.fake_publisher
   ```

   The logger prints a summary every 10 seconds and writes CSV files to `data/raw/<date>-fake-test/`. Press Ctrl+C in each terminal to stop.

5. Run the tests:

   ```powershell
   python -m pytest
   ```

6. Check the ML pipeline on synthetic sessions:

   ```powershell
   python -m ml.synth
   python -m ml.train --data data/synthetic
   ```

   The score it prints only proves the code runs. Never report it.

### One command for the real unit

When the unit is on the network, the launcher runs the whole laptop side: Mosquitto with `server/mosquitto.conf`, the broker beacon the unit uses to [find the laptop](docs/firmware.md#finding-the-broker), the logger, the detector, and the dashboard on `http://127.0.0.1:8080`. It waits for the unit, opens the dashboard in Live mode and shows a status screen (broker, logger session, unit online, last status, message rates, laptop clock offset).

```powershell
python -m invigil start
python -m invigil status
python -m invigil stop
python -m invigil calibrate
```

Or double-click `invigil.bat`, and run `python -m invigil shortcut` once to put it on the desktop. It needs the broker setup from [Using the real unit](docs/setup.md#using-the-real-unit) first. `calibrate` records 60 s at each distance from 0.5 to 3.5 m and labels every step. Details are in [The launcher](docs/setup.md#the-launcher-everything-from-one-command).

**Linux and macOS:** use `python3 -m venv .venv` and `source .venv/bin/activate`. Install Mosquitto with your package manager (`sudo apt install mosquitto` or `brew install mosquitto`) and start it with `mosquitto -v` if it is not already running. Every `python -m ...` command is the same.

More detail:

- [Setup and operation](docs/setup.md): config file, command options, broker setup for the real unit, CSV formats, what the logger rejects.
- [Address hashing](docs/hashing.md): the hashing rule and the test vector the firmware must reproduce.
- [Data collection protocol](docs/data-protocol.md): how to record and label sessions so the accuracy number is honest.
- [Firmware plan](docs/firmware.md): modules and what must be measured on the real unit.

## Dashboard

The web app in `dashboard/` shows the live hall map and alerts, the recorded sessions, the test results, the unit's health and the settings. It is built with Vite, React, TypeScript, Tailwind CSS and shadcn/ui, and themed from [docs/brand](docs/brand/README.md).

Install [Node.js](https://nodejs.org/) 24 and [pnpm](https://pnpm.io/installation), then run it from the `dashboard/` folder:

```powershell
cd dashboard
pnpm install
pnpm dev
```

Open `http://localhost:5173`. It starts in Demo, so it needs no broker and no hardware.

### Demo and Live

The dashboard reads everything through one data interface with two sources. Pick one in Settings.

- **Demo** (the default) makes mock readings in the browser. They follow the [MQTT contract](docs/contract.md) and use the same placeholder numbers as the fake publisher: the right shape, not the right physics. A "Demo data" badge stays in the top bar while Demo is active.
- **Live** connects to Mosquitto with mqtt.js over WebSockets and subscribes to `invigil/node/+/+`.

In Live, the alerts, the hall map and the `NEAR` banner fill from the detector's messages ([Detections](docs/contract.md#detections)), so the detector must be running (`invigil start` runs it). Sessions only fills in Demo until the server has an API for it.

The Results page shows the measured results in both sources: `python -m invigil results` writes them from the CSV files in `docs/results` to `src/data/measured-results.json`, which the build bundles, so the page and each test's `report.md` show the same numbers. Only when nothing has been measured does Demo show sample figures, marked as such. The How it works page reads its text from [docs/site-text.md](docs/site-text.md).

For a projector, `python -m invigil demo` opens the dashboard full screen with Demo data, and `python -m invigil demo --fake` runs everything with a fake unit in Live mode ([launcher](docs/setup.md#the-launcher-everything-from-one-command)).

### Run it against the fake publisher

A browser cannot open a plain MQTT socket, so `server/mosquitto.conf` has a second listener: WebSockets on port 9001. The unit and the Python tools keep using port 1883, and the login in the config applies to both listeners. The Windows Mosquitto service has no WebSockets listener, so use the project config:

1. Start the broker as in [Using the real unit](docs/setup.md#using-the-real-unit): stop the Windows service, create `server/mosquitto.passwd` if you have not, then run:

   ```powershell
   mosquitto -c server/mosquitto.conf -v
   ```

   The log should show a listen socket on port 1883 and another on port 9001.

2. Put the same username and password in `server/config.toml`, then start the fake unit in a second terminal:

   ```powershell
   python -m server.fake_publisher
   ```

3. Start the dashboard in a third terminal with `pnpm dev`, open Settings, choose Live, set the broker URL to `ws://localhost:9001`, enter the username and password, and save. The password is kept for that browser tab only.

The top bar changes to "Unit N1 Online". The Unit page shows a status message every 10 s and the channel scan. The Live page counts the devices heard and charts their RSSI, and the hashes match the ground truth the fake publisher prints.

Every live message is checked the same way `server/contract.py` checks it: a 12-character hashed address, `ts` in milliseconds, 126 hit counts, and so on. A message that fails is dropped, counted, and listed with its reason on the Unit page. It never reaches a chart.

To read the dashboard from a phone on the same network, run `pnpm dev --host` and use the laptop's IP address in both the page URL and the broker URL.

### Public demo build

Setting `VITE_DEMO_ONLY=true` at build time makes a demo-only dashboard for the public site. It always uses the Demo source, hides the Demo and Live switch and the broker fields in Settings, keeps the "Demo data" badge, and adds a notice at the top that links to invigil.xyz and this repo. Without the variable, nothing changes. Only the exact value `true` turns it on.

To try it locally:

```powershell
$env:VITE_DEMO_ONLY = "true"
pnpm dev
```

Vercel project settings:

| Setting | Value |
| --- | --- |
| Root Directory | `dashboard` |
| Framework Preset | Vite |
| Build Command | `pnpm build` |
| Output Directory | `dist` |
| Environment Variable | `VITE_DEMO_ONLY` = `true` |
| Ignored Build Step | `git diff HEAD^ HEAD --quiet -- .` |

The ignored build step runs inside the root directory, so a commit that does not touch `dashboard/` skips the deploy.

### Checks

CI runs the same four commands in `dashboard/`:

```powershell
pnpm lint
pnpm typecheck
pnpm test
pnpm build
```

The hall size and the seat positions on the map are placeholders in `dashboard/src/data/hall.ts`. Measure the real hall and replace them.

## Repo layout

| Folder | What goes there |
| --- | --- |
| `firmware/` | Pico 2 W unit code (Pico SDK, C, CMake) |
| `invigil/` | The launcher: `python -m invigil start`, `stop`, `status`, `calibrate` |
| `server/` | MQTT logger, detector, fake data publisher, later the dashboard API |
| `ml/` | `features.py`, `label.py`, `train.py`, `synth.py` |
| `data/raw/` | Recorded sessions. Gitignored, never committed |
| `data/samples/` | Small anonymized samples that are safe to commit |
| `dashboard/` | Web app: live hall map, alerts, sessions, results, unit health |
| `simulation/` | Digital twin built from real calibration data. Not started |
| `docs/` | Contract, protocols, brand assets, and `results/` for every calibration or test run |

## Design requirements

The prototype is tested against these six requirements. Live results are from [2026-12-07](docs/results/2026-12-07-live-tests/report.md) (a phone, one room); accuracy is on sessions the model never saw ([model v2](docs/results/2026-11-23-model-v2/report.md)).

| # | Requirement | Target | Result |
| --- | --- | --- | --- |
| 1 | Response time | At most 5 s from when a device starts transmitting | Median 1.25 s, 20 of 20 within 5 s |
| 2 | Device type accuracy | At least 85% on held-out sessions | 100% of 1,256 windows (phones and an earpiece; the smartwatch is not fully tested) |
| 3 | Near / not-near accuracy | At least 80% on held-out sessions. Near means under 1 m from the unit. This replaced three distance bands (near, mid, far) because calibration showed RSSI cannot separate 1.5 m from 3.5 m indoors with one unit | 84.2% balanced accuracy |
| 4 | Alert latency | Unit to dashboard within 2 s | p95 0.53 s to the screen, 10 of 10 within 2 s |
| 5 | False alarms | At most 1 per exam hour | 0 in 60 minutes, one room |
| 6 | Detection range | At least 3 m, covering a 6-seat mini hall | Phone found 10 of 10 at 3 m and at 3.5 m |

## Roadmap

Phase 1, one unit:

- [x] MQTT contract, logger and fake publisher
- [x] ML pipeline with held-out session testing
- [ ] Firmware: BLE scanner, channel scanner, Wi-Fi and MQTT link
- [ ] Calibration: signal strength at each distance, sweep timing, thresholds
- [ ] Dataset: about 72 labeled sessions plus a sealed test set
- [x] Dashboard on demo data and on live readings from the broker
- [x] Detections on MQTT, so the live hall map and alerts fill from the real models
- [ ] Digital twin built from the calibration data

Phase 2, later:

- More units, for seat-level location.
- A cellular detector, for phones with Bluetooth off.

## Privacy and responsible use

- **Receive only.** The unit listens. It never transmits to jam, block or interfere with any signal, and this project will not accept code that does.
- **Addresses are hashed.** Every Bluetooth address is salted and hashed (SHA-256, first 12 hex characters) before it touches disk or reaches the dashboard. Raw MAC addresses, audio and packet contents are never stored. See [address hashing](docs/hashing.md).
- **Raw captures stay on the laptop.** `data/raw/` is gitignored. Only anonymized samples are shared.
- **Get permission.** Use Invigil only with the permission of whoever runs the exam, and tell the people in the hall. Do not use it to watch people anywhere else.
- **Follow the law.** Radio monitoring and data protection rules differ between countries. Check the radio and privacy law where you are before you switch it on.
- **It is a detector, not a verdict.** A detection means a radio signal was heard. It does not prove anyone cheated. A person must check before anyone is accused.

To report a privacy or security problem, see [SECURITY.md](SECURITY.md).

## Contributing

Bug reports, ideas and pull requests are welcome. Read [CONTRIBUTING.md](CONTRIBUTING.md) and the [Code of Conduct](CODE_OF_CONDUCT.md) first. To cite the project, use [CITATION.cff](CITATION.cff).

## Team

Team 12323, Alexandria STEM School, Egypt. Grade 12 capstone, 2026-2027.

- Ahmed Khalifa
- Ali Hamdeen
- Mohanad Tarek

## Acknowledgements

To be added: teachers, mentors and everyone who lent a device for testing.

## License

- **Code:** [MIT](LICENSE).
- **Documentation and images in `docs/`:** [Creative Commons Attribution 4.0 International (CC BY 4.0)](https://creativecommons.org/licenses/by/4.0/).
- **The Invigil name and logo:** covered by neither license. You may show them when referring to Invigil. Please do not use them for your own product. See the [brand notes](docs/brand/README.md).
