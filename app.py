"""Warehouse / asset-protection positioning server.
   python app.py   ->  dashboard at http://127.0.0.1:5000
   Sim mode: fake forklift, pallet (theft demo), tool kit, worker.
   Real mode: ESP32 tags POST to /api/report; this laptop is also tag 'LAPTOP'.
"""
import os
import threading
import time
import joblib
import numpy as np
from flask import Flask, jsonify, request, send_from_directory
from config import *
from tracker import Tracker

app = Flask(__name__, static_folder="static")
model = joblib.load(MODEL_FILE) if os.path.exists(MODEL_FILE) else None
if model is not None and hasattr(model, "n_jobs"):
    model.n_jobs = 1
tracker = Tracker(model)


def move_toward(pos, target, step):
    d = target - pos
    n = np.linalg.norm(d)
    return target.copy() if n <= step else pos + d / n * step


def sim_loop():
    from simulator import simulate_rssi
    rng = np.random.default_rng(11)
    t0 = time.time()
    pos = {"FORKLIFT-1": np.array([3.0, 6.0]), "PALLET-A": np.array([10.0, 3.0]),
           "TOOLKIT-1": np.array([10.0, 9.0]), "STAFF-07": np.array([2.0, 2.0])}
    target = {k: None for k in pos}
    speed = {"FORKLIFT-1": 1.5, "STAFF-07": 1.0}
    pick = lambda: rng.uniform([1, 1], [AREA[0] - 1, AREA[1] - 1])
    while True:
        tick, t = time.time(), time.time() - t0
        for tag in pos:
            if tag in speed:                                  # wanderers
                if target[tag] is None or np.linalg.norm(target[tag] - pos[tag]) < 0.5:
                    target[tag] = pick()
                pos[tag] = move_toward(pos[tag], target[tag], speed[tag] * SCAN_INTERVAL)
            elif tag == "PALLET-A" and t > SIM_THEFT_AT:      # theft: carried to the exit gate
                pos[tag] = move_toward(pos[tag], np.array([17.0, 10.5]), 1.0 * SCAN_INTERVAL)
            if tag == "TOOLKIT-1" and 30 < t < 50:           # battery dies / tag removed
                continue
            tracker.update(tag, simulate_rssi(pos[tag], rng), truth=pos[tag].copy())
        tracker.check_offline()
        time.sleep(max(0, SCAN_INTERVAL - (time.time() - tick)))


def local_scan_loop():
    from scanner import scan, to_vector
    while True:
        try:
            tracker.update(LOCAL_TAG, to_vector(scan()))
        except Exception as e:
            print("scan error:", e)
        tracker.check_offline()
        time.sleep(SCAN_INTERVAL)


def watchdog_loop():
    while True:
        tracker.check_offline()
        time.sleep(2)


@app.route("/")
def index():
    return send_from_directory("static", "index.html")


@app.route("/api/state")
def api_state():
    snap = tracker.snapshot()
    return jsonify({**snap, "mode": MODE, "area": AREA, "has_model": model is not None,
                    "zones": [{"name": k, "rect": v["rect"], "type": v["type"]} for k, v in ZONES.items()],
                    "aps": [{"id": a["id"], "x": a["x"], "y": a["y"]} for a in APS]})


@app.route("/api/report", methods=["POST"])
def api_report():
    """ESP32 tags call this. JSON: {"tag": "FORKLIFT-1", "rssi": [-60,-72,-100,-80]}  (AP order of config.APS)
       or {"tag": ..., "rssi": {"aa:bb:..": -60, ...}} keyed by BSSID."""
    if API_KEY and request.headers.get("X-API-Key") != API_KEY:
        return jsonify({"ok": False, "error": "bad api key"}), 401
    js = request.get_json(force=True, silent=True) or {}
    tag, r = js.get("tag"), js.get("rssi")
    if not tag or r is None:
        return jsonify({"ok": False, "error": "need tag and rssi"}), 400
    if isinstance(r, dict):
        r = [r.get(a["bssid"].lower(), MISSING_RSSI) for a in APS]
    if len(r) != len(APS):
        return jsonify({"ok": False, "error": f"expected {len(APS)} rssi values"}), 400
    tracker.update(str(tag), np.array(r, dtype=float))
    return jsonify({"ok": True})


@app.route("/api/latest/<tag>")
def api_latest(tag):
    d = tracker.latest(tag)
    return (jsonify(d), 200) if d else (jsonify({"error": "unknown tag"}), 404)


@app.route("/api/rearm/<tag>", methods=["POST"])
def api_rearm(tag):
    return jsonify({"ok": tracker.rearm(tag)})


if __name__ == "__main__":
    threading.Thread(target=watchdog_loop, daemon=True).start()
    if MODE == "sim":
        threading.Thread(target=sim_loop, daemon=True).start()
    else:
        threading.Thread(target=local_scan_loop, daemon=True).start()
    host = os.environ.get("IPS_HOST", "0.0.0.0" if MODE == "real" else "127.0.0.1")
    print(f"Mode: {MODE} | model: {'yes' if model else 'NO (trilateration only)'} | http://127.0.0.1:5000 (listening on {host})")
    app.run(host=host, port=5000, debug=False, threaded=True)
