# The 24 features of each window

Each session is cut into windows of 5 s, a new one every 1 s, and these features are computed for each device in each window by `ml/features.py`, the same code in training and in the live detector.

Table: The 24 features of each 5 s window and why each was chosen

| Feature | What it measures | Model | Why it was chosen |
| --- | --- | --- | --- |
| Number of advertisements | Advertisements of the device heard in the window | Type | Phones and earbuds advertise at different rates |
| Median time between advertisements, and its standard deviation | The advertising interval in ms; the median is not changed much by a missed packet | Type | Each kind of device has its own advertising interval |
| Median, mean, minimum and maximum RSSI | Signal strength of the device in the window, in dBm | Type and near | The RSSI falls with distance (log-distance path loss model); the median is not pulled by single readings |
| Standard deviation of the RSSI | Spread of the signal strength in the window, in dB | Type and near | Reflections make single readings vary |
| Manufacturer ID, 9 columns: Apple, Samsung, Google, Microsoft, Xiaomi, Huawei, Oraimo, other, none | The Bluetooth company ID in the advertisement | Type | The maker hints at the kind of device |
| Spectrum, 7 columns: sweeps, mean share of channels hit, active channels, runs of active channels, longest run, scattered hits, share on the advertising channels | Activity of the whole 2.4 GHz band in the window | Type | Wi-Fi forms wide blocks of busy channels and Bluetooth audio scattered hits |

The near / not-near model uses the five RSSI features only. The spectrum features describe the whole room, not one device, and they followed the room's Wi-Fi traffic rather than distance; the advertising timing and the manufacturer ID identify the device, so with them the model learned which device had been recorded far away instead of the distance.
