# Warehouse Asset Tracking & Security (Wi-Fi RSSI trilateration + ML fingerprinting)

## Quick demo (no hardware)
    python -m venv venv ; venv\Scripts\activate ; pip install -r requirements.txt
    python collect.py --simulate
    python train.py
    python evaluate_alerts.py     # zone accuracy, false alarms, theft-detection delay
    python app.py                 # http://127.0.0.1:5000  (a pallet "theft" starts after 40 s)

## What it does
- Tracks many tags (forklifts, pallets, tools, staff) on a live zone map.
- Alerts: RESTRICTED_ZONE, OUTSIDE_AUTHORISED, ASSET_AT_EXIT, ASSET_MOVED (theft/handling), TAG_OFFLINE.
- Logs everything to data/events.csv and data/positions.csv.
- Edit ZONES, TAGS and the margins in config.py to match your site.

## Real deployment
1. Place 4+ Wi-Fi APs (or phone hotspots for a trial); put their BSSIDs and x,y in config.py (APS, AREA).
2. Define ZONES and TAGS in config.py.
3. Flash esp32_tag/esp32_tag.ino on one ESP32 per asset (edit the top of the file).
4. Start the server:   set IPS_MODE=real   (and optionally set IPS_API_KEY=secret)   python app.py
5. Survey with the SAME tag type you will deploy:
       python collect.py --tag FORKLIFT-1      (stand at known x,y, type "x y", it records readings)
6. python train.py, restart app.py. Re-survey when APs or layout change.
7. Measure your own accuracy at spots you did not survey before trusting alerts.
