# How it works

The text of the dashboard's How it works page. Edit it here; the dashboard bundles this file. Headings start with `##`, list lines with `- `, and every other line is a paragraph.

## The problem

Phones, Bluetooth earpieces and smartwatches can carry answers into an exam hall, and an invigilator cannot see a radio signal. Handheld detectors only hear phone calls, and cameras film every student but still miss an earpiece deep in the ear.

## What Invigil does

Invigil listens to the 2.4 GHz band, where phones, earpieces and smartwatches all talk, and tells the invigilator which banned devices are in the hall and whether one is under 1 m from the unit. It only listens: nothing is jammed and no one is filmed.

## The unit

- A Raspberry Pi Pico 2 W hears Bluetooth Low Energy advertisements and reads their signal strength (RSSI) and maker code.
- An nRF24L01+ radio sweeps the 126 channels of the band, where Bluetooth audio shows up as scattered hits.
- Device addresses are hashed on the unit, so no real address leaves it.
- The unit sends its readings over Wi-Fi with MQTT to the laptop. It costs about 1,360 EGP.

## On the laptop

- A logger checks every message against the contract and saves it.
- The detector takes a 5 s window of readings about once a second, and two random forest models decide the device type (phone, earpiece or smartwatch) and whether it is near (under 1 m) or not.
- The invigilator's own phone is on a whitelist and never raises an alert.
- This dashboard shows the alerts, the hall map and the signal of each device.

## Two ways to use it

- Watch mode: the unit sits on the invigilator's desk and lists every banned device it hears.
- Search mode: the invigilator carries the unit along the rows, and a NEAR banner shows when a banned device is under 1 m away.

## The cloud

Only the alerts leave the laptop: the hashed address, the type and near or not near, over TLS to a cloud MQTT broker. Nothing comes back in. If the internet drops, the unit, the laptop and this dashboard keep working.

## What we measured

All six design requirements were met in our tests: alerts in a median of 1.25 s, 95% of alerts on screen within 0.53 s, no false alarm in an hour, a phone found at 3.5 m, every tested phone and earpiece named correctly, and 84.2% balanced accuracy for near or not near. The Results page has every figure.
