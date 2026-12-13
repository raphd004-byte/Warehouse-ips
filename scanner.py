"""Real Wi-Fi scanning. Run `python scanner.py` to list nearby BSSIDs + RSSI."""
import platform
import re
import subprocess
import numpy as np
from config import APS, MISSING_RSSI


def _scan_windows():
    out = subprocess.run(["netsh", "wlan", "show", "networks", "mode=bssid"],
                         capture_output=True, text=True, errors="ignore").stdout
    res, cur = {}, None
    for line in out.splitlines():
        m = re.match(r"\s*BSSID\s+\d+\s*:\s*([0-9a-fA-F:]{17})", line)
        if m:
            cur = m.group(1).lower()
            continue
        m = re.match(r"\s*Signal\s*:\s*(\d+)%", line)
        if m and cur:
            res[cur] = int(m.group(1)) / 2 - 100  # quality % -> approx dBm
            cur = None
    return res


def _scan_linux():
    out = subprocess.run(["nmcli", "-t", "-f", "BSSID,SIGNAL", "dev", "wifi", "list", "--rescan", "yes"],
                         capture_output=True, text=True, errors="ignore").stdout
    res = {}
    for line in out.splitlines():
        if ":" not in line:
            continue
        left, sig = line.rsplit(":", 1)
        res[left.replace("\\:", ":").lower()] = int(sig) / 2 - 100
    return res


def scan():
    """Return {bssid: rssi_dbm}."""
    system = platform.system()
    if system == "Windows":
        return _scan_windows()
    if system == "Linux":
        return _scan_linux()
    raise NotImplementedError("Real scanning supports Windows and Linux. Use IPS_MODE=sim or an ESP32.")


def to_vector(scan_dict):
    """Convert a scan into a vector ordered like config.APS."""
    return np.array([scan_dict.get(a["bssid"].lower(), MISSING_RSSI) for a in APS], dtype=float)


if __name__ == "__main__":
    data = scan()
    if not data:
        print("No networks found. Turn on Wi-Fi and (Windows) Location services.")
    for b, r in sorted(data.items(), key=lambda kv: -kv[1]):
        print(f"{b}   {r:6.1f} dBm")
