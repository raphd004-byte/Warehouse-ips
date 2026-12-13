"""Compare trilateration vs ML vs hybrid, and the live (filtered) pipeline. Saves error_cdf.png.
Uses simulated test points; for real data, replace the generator with your own test CSV."""
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from config import *
from simulator import simulate_rssi
from engine import PositioningEngine

rng = np.random.default_rng(123)
eng = PositioningEngine()
if eng.model is None:
    raise SystemExit("No trained model. Run: python collect.py --simulate && python train.py")

errs = {"trilateration": [], "ml": [], "hybrid": []}
for _ in range(500):
    p = rng.uniform([0, 0], AREA)
    est = eng.predict_raw(simulate_rssi(p, rng))
    for k in errs:
        if est[k] is not None:
            errs[k].append(np.linalg.norm(est[k] - p))

# Live pipeline test: a person walking along a path (RSSI smoothing + Kalman)
walk_e, raw_e = [], []
eng2 = PositioningEngine()
for t in range(150):
    p = np.array([2 + 16 * t / 150, 6 + 4 * np.sin(t / 15)])
    v = simulate_rssi(p, rng)
    est = eng2.estimate(v)
    raw_e.append(np.linalg.norm(eng2.predict_raw(v)["hybrid"] - p))
    walk_e.append(np.linalg.norm(est["filtered"] - p))

print(f"{'Method':26s} {'mean (m)':>9s} {'RMSE (m)':>9s} {'90th pct':>9s}")
for k, v in errs.items():
    v = np.array(v)
    print(f"{k:26s} {v.mean():9.2f} {np.sqrt((v**2).mean()):9.2f} {np.percentile(v, 90):9.2f}")
for name, v in [("hybrid, unfiltered (walk)", raw_e), ("hybrid + Kalman (walk)", walk_e)]:
    v = np.array(v)
    print(f"{name:26s} {v.mean():9.2f} {np.sqrt((v**2).mean()):9.2f} {np.percentile(v, 90):9.2f}")

plt.figure(figsize=(6, 4))
for k, v in errs.items():
    v = np.sort(v)
    plt.plot(v, np.arange(1, len(v) + 1) / len(v), label=k)
plt.xlabel("Positioning error (m)"); plt.ylabel("CDF"); plt.grid(alpha=.3); plt.legend()
plt.tight_layout(); plt.savefig("error_cdf.png", dpi=150)
print("Saved error_cdf.png")
