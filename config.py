"""Central settings. Edit AP positions/BSSIDs to match YOUR building."""
import os
import warnings
import numpy as np

# scikit-learn/joblib version mismatch prints a harmless warning on every prediction
warnings.filterwarnings("ignore", message=".*sklearn.utils.parallel.delayed.*")
warnings.filterwarnings("ignore", category=UserWarning, module="sklearn.utils.parallel")

# "sim"  -> synthetic Wi-Fi data (works anywhere, no hardware)
# "real" -> scan real Wi-Fi with your laptop (Windows netsh / Linux nmcli)
MODE = os.environ.get("IPS_MODE", "sim").lower()

AREA = (20.0, 12.0)  # floor size in metres (width x, height y)

# Access points: id, BSSID (MAC, lower-case; only needed in real mode), position in metres.
# In real mode run `python scanner.py` to list nearby BSSIDs, then paste yours here.
APS = [
    {"id": "AP1", "bssid": "aa:bb:cc:dd:ee:01", "x": 0.0,  "y": 0.0},
    {"id": "AP2", "bssid": "aa:bb:cc:dd:ee:02", "x": 20.0, "y": 0.0},
    {"id": "AP3", "bssid": "aa:bb:cc:dd:ee:03", "x": 20.0, "y": 12.0},
    {"id": "AP4", "bssid": "aa:bb:cc:dd:ee:04", "x": 0.0,  "y": 12.0},
]
AP_IDS = [a["id"] for a in APS]
AP_XY = np.array([[a["x"], a["y"]] for a in APS])

# Path-loss model: RSSI = A_REF - 10 * N * log10(d)
A_REF = -40.0        # RSSI at 1 m (calibrate this in real life)
PATH_LOSS_N = 2.8    # indoor exponent (2 free space, 3-4 many walls)
MISSING_RSSI = -100.0  # value used when an AP is not heard

GRID_STEP = 2.0          # spacing of fingerprint points (m)
SAMPLES_PER_POINT = 20   # scans per fingerprint point (sim); real mode asks you
HYBRID_ML_WEIGHT = 0.7   # hybrid = w*ML + (1-w)*trilateration
SCAN_INTERVAL = 1.0      # seconds between live updates

DATA_DIR = "data"
MODEL_DIR = "models"
DATA_FILE = os.path.join(DATA_DIR, "fingerprints.csv")
MODEL_FILE = os.path.join(MODEL_DIR, "best.joblib")


# ======================= WAREHOUSE / ASSET PROTECTION =======================
# Zones are rectangles (x1, y1, x2, y2) in metres. type: general | restricted | exit
ZONES = {
    "Loading Dock": {"rect": (0, 0, 6, 12),   "type": "general"},
    "Storage A":    {"rect": (6, 0, 14, 6),   "type": "general"},
    "Workshop":     {"rect": (6, 6, 14, 12),  "type": "general"},
    "Vault":        {"rect": (14, 0, 20, 5),  "type": "restricted"},
    "Exit Gate":    {"rect": (14, 9, 20, 12), "type": "exit"},
}

# Tracked tags. allowed=None means "anywhere"; forbidden zones always alert.
# stationary=True: alert if the asset moves away from where it was first seen (theft/handling).
TAGS = {
    "FORKLIFT-1": {"label": "Forklift 1",        "kind": "vehicle", "allowed": None, "forbidden": ["Vault"], "stationary": False},
    "PALLET-A":   {"label": "High-value pallet", "kind": "asset",   "allowed": ["Storage A", "Loading Dock"], "forbidden": [], "stationary": True},
    "TOOLKIT-1":  {"label": "Tool kit",          "kind": "asset",   "allowed": ["Workshop"], "forbidden": [], "stationary": True},
    "STAFF-07":   {"label": "Worker 07",         "kind": "person",  "allowed": None, "forbidden": ["Vault"], "stationary": False},
}

CONFIRM_UPDATES = 3     # consecutive readings needed before an alert is raised/cleared (stops flicker)
MOVE_THRESHOLD = 3.0    # metres an "asset" may drift (positioning noise) before ASSET_MOVED
OFFLINE_SEC = 8.0       # no report for this long -> TAG_OFFLINE
LOCAL_TAG = "LAPTOP"    # in real mode, this laptop's own scans are reported as this tag
API_KEY = os.environ.get("IPS_API_KEY", "")   # if set, /api/report needs header X-API-Key
SIM_THEFT_AT = float(os.environ.get("IPS_THEFT_AT", 40))   # seconds until the simulated theft starts

# Safety margins (metres) so a 1-2 m positioning error does not trigger false alarms:
OUTSIDE_MARGIN = 2.0    # asset must be this far OUTSIDE its allowed zones before an alert
RESTRICT_MARGIN = 0.5   # person/vehicle must be this far INSIDE a restricted zone
ANCHOR_WARMUP = 20      # updates ignored before a stationary asset's home position is recorded
ANCHOR_SAMPLES = 10     # updates averaged to get that home position
CLEAR_UPDATES = 8      # readings an alert condition must stay false before the alert clears (stops flicker)
