"""OFFLINE PHASE - build the fingerprint database.
  python collect.py --simulate     synthetic data (no hardware)
  python collect.py                real scanning: stand at a known (x, y), type it, it records scans
"""
import argparse
import os
import numpy as np
import pandas as pd
from config import *


def simulate():
    from simulator import simulate_rssi
    rng = np.random.default_rng(1)
    rows = []
    for x in np.arange(0, AREA[0] + 1e-6, GRID_STEP):
        for y in np.arange(0, AREA[1] + 1e-6, GRID_STEP):
            for _ in range(SAMPLES_PER_POINT):
                rows.append([x, y, *simulate_rssi((x, y), rng)])
    return pd.DataFrame(rows, columns=["x", "y"] + AP_IDS)


def from_tag(tag, server):
    """Fingerprint using an ESP32 tag that is already reporting to the running server."""
    import json, time, urllib.request
    rows = []
    print(f"Collecting from tag {tag} via {server}. Type 'x y' for the tag's current spot (q to finish).")
    while True:
        s = input("position> ").strip()
        if s.lower() == "q":
            break
        try:
            x, y = map(float, s.replace(",", " ").split())
        except ValueError:
            print("Format: 5 3")
            continue
        n, last, waited = int(input("number of readings [20]> ") or 20), None, 0
        got = 0
        while got < n and waited < 60:
            try:
                d = json.load(urllib.request.urlopen(f"{server}/api/latest/{tag}", timeout=5))
            except Exception as e:
                print("  server/tag not reachable:", e)
                time.sleep(2)
                waited += 2
                continue
            if d["t"] != last:
                last = d["t"]
                rows.append([x, y, *d["rssi"]])
                got += 1
                print(f"  reading {got}/{n}", end="\r")
            time.sleep(0.3)
        print(f"  saved {got} readings at ({x}, {y})")
    return pd.DataFrame(rows, columns=["x", "y"] + AP_IDS)


def real():
    import time
    from scanner import scan, to_vector
    rows = []
    print("Type 'x y' in metres for your current spot (or q to finish).")
    while True:
        s = input("position> ").strip()
        if s.lower() == "q":
            break
        try:
            x, y = map(float, s.replace(",", " ").split())
        except ValueError:
            print("Format: 5 3")
            continue
        n = int(input("number of scans [10]> ") or 10)
        for i in range(n):
            rows.append([x, y, *to_vector(scan())])
            print(f"  scan {i + 1}/{n}", end="\r")
            time.sleep(0.5)
        print(f"  saved {n} scans at ({x}, {y})")
    return pd.DataFrame(rows, columns=["x", "y"] + AP_IDS)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--simulate", action="store_true")
    ap.add_argument("--tag", help="collect from an ESP32 tag id reporting to the server, e.g. FORKLIFT-1")
    ap.add_argument("--server", default="http://127.0.0.1:5000")
    args = ap.parse_args()
    os.makedirs(DATA_DIR, exist_ok=True)
    df = simulate() if args.simulate else (from_tag(args.tag, args.server) if args.tag else real())
    if os.path.exists(DATA_FILE) and not args.simulate:
        df = pd.concat([pd.read_csv(DATA_FILE), df])
    df.to_csv(DATA_FILE, index=False)
    print(f"Saved {len(df)} rows -> {DATA_FILE}")
