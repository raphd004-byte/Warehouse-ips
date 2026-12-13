"""Measure what matters for a warehouse system (simulated data):
 1) zone classification accuracy  2) false alarms on a stationary asset
 3) detection delay when an asset is carried away  -> use these numbers in your report."""
import numpy as np
from config import *
from simulator import simulate_rssi
from engine import PositioningEngine
from tracker import Tracker
from zones import zone_of
import joblib, os

if not os.path.exists(MODEL_FILE):
    raise SystemExit("Run first: python collect.py --simulate && python train.py")
model = joblib.load(MODEL_FILE); model.n_jobs = 1
rng = np.random.default_rng(5)

# 1) zone accuracy
eng, ok, n = PositioningEngine(model=model), 0, 600
for _ in range(n):
    p = rng.uniform([0, 0], AREA)
    ok += zone_of(eng.predict_raw(simulate_rssi(p, rng))["hybrid"]) == zone_of(p)
print(f"1) Zone classification accuracy (single reading, all points): {100 * ok / n:.1f}%")
ok2 = n2 = 0
from zones import dist_outside, depth_inside
for _ in range(1500):
    p = rng.uniform([0, 0], AREA)
    if min(abs(depth_inside(p, z)) for z in ZONES) < 1.5 and zone_of(p) != "Open floor":
        continue   # skip points within 1.5 m of a zone border
    n2 += 1
    ok2 += zone_of(eng.predict_raw(simulate_rssi(p, rng))["hybrid"]) == zone_of(p)
print(f"   ... for points more than 1.5 m from any zone border: {100 * ok2 / n2:.1f}%  (n={n2})")

# 2) false alarms: asset sits still for 20 simulated minutes
tr = Tracker(model, log=False)
t = 0.0
for _ in range(1200):
    tr.update("PALLET-A", simulate_rssi(np.array([10.0, 3.0]), rng), ts=t); t += 1
bad = [a for a in tr.alerts if a["tag"] == "PALLET-A"]
print(f"2) False alarms on a stationary pallet over 20 min: {len(bad)}  {[a['type'] for a in bad]}")

# 3) theft: stationary 60 s, then carried to the exit gate at 1 m/s
tr, pos, t = Tracker(model, log=False), np.array([10.0, 3.0]), 0.0
goal, start = np.array([17.0, 10.5]), None
first = {}
for step in range(240):
    if step >= 60:
        start = start or t
        d = goal - pos
        pos = goal.copy() if np.linalg.norm(d) < 1 else pos + d / np.linalg.norm(d)
    tr.update("PALLET-A", simulate_rssi(pos, rng), ts=t)
    for a in tr.alerts:
        first.setdefault(a["type"], a["ts"])
    t += 1
print("3) Theft scenario (carried at 1 m/s):")
for typ, ts in sorted(first.items(), key=lambda kv: kv[1]):
    print(f"   {typ:20s} raised {ts - start:5.1f} s after the asset started moving")
