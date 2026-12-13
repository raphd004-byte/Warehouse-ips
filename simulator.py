"""Synthetic RSSI generator (so you can develop without hardware).
Includes noise, per-AP different path-loss exponents and a fixed 'wall shadowing'
pattern. Trilateration cannot know the shadowing, but fingerprinting learns it -
just like real buildings."""
import numpy as np
from config import APS, A_REF, MISSING_RSSI

_TRUE_N = np.array([2.4, 3.0, 2.7, 3.3])


def _shadow(x, y, i):
    return 4.0 * np.sin(0.55 * x + i) * np.cos(0.45 * y + 2 * i)


def simulate_rssi(pos, rng, noise_sigma=2.5, dropout=0.02):
    x, y = pos
    out = np.empty(len(APS))
    for i, ap in enumerate(APS):
        d = max(np.hypot(x - ap["x"], y - ap["y"]), 0.5)
        r = (A_REF - 10 * _TRUE_N[i % len(_TRUE_N)] * np.log10(d)
             + _shadow(x, y, i) + rng.normal(0, noise_sigma))
        out[i] = MISSING_RSSI if (rng.random() < dropout or r < -95) else r
    return out
