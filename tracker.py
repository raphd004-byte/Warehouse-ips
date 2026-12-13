"""Multi-tag tracking, zone logic and alert rules for warehouse / asset protection."""
import csv
import os
import threading
import time
from collections import deque
import numpy as np
from config import *
from engine import PositioningEngine
from zones import zone_of, zone_type, dist_outside, depth_inside

DEFAULT_RULE = {"label": None, "kind": "asset", "allowed": None, "forbidden": [], "stationary": False}
EVENTS_FILE = os.path.join(DATA_DIR, "events.csv")
POS_FILE = os.path.join(DATA_DIR, "positions.csv")


class TagState:
    def __init__(self, tag, model):
        self.tag = tag
        rule = TAGS.get(tag, DEFAULT_RULE)
        if rule.get("stationary"):   # heavy smoothing: it should not move, so trust the average
            self.engine = PositioningEngine(model=model, smooth=5, q=0.002, r=4.0)
        else:
            self.engine = PositioningEngine(model=model)
        self.pos = None
        self.zone = None
        self.last_seen = 0.0
        self.last_t = None
        self.online = False
        self.rssi = []
        self.est = {}
        self.truth = None
        self.trail = deque(maxlen=40)
        self.counts = {}
        self.active = {}
        self.anchor = None
        self.anchor_buf = []
        self.n_seen = 0


class Tracker:
    def __init__(self, model=None, log=True):
        self.model = model
        self.tags = {}
        self.alerts = deque(maxlen=200)
        self.lock = threading.RLock()
        self.log = log
        self._id = 0
        if log:
            os.makedirs(DATA_DIR, exist_ok=True)
            self._header(EVENTS_FILE, ["time", "tag", "type", "severity", "message", "status"])
            self._header(POS_FILE, ["time", "tag", "x", "y", "zone"])

    # ---------- logging ----------
    @staticmethod
    def _header(path, cols):
        if not os.path.exists(path):
            with open(path, "w", newline="") as f:
                csv.writer(f).writerow(cols)

    def _write(self, path, row):
        if self.log:
            with open(path, "a", newline="") as f:
                csv.writer(f).writerow(row)

    @staticmethod
    def _stamp(ts):
        return time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(ts))

    # ---------- alerts ----------
    def _raise(self, st, typ, sev, msg, ts):
        self._id += 1
        a = {"id": self._id, "ts": ts, "time": time.strftime("%H:%M:%S", time.localtime(ts)),
             "tag": st.tag, "type": typ, "severity": sev, "message": msg, "active": True}
        st.active[typ] = a
        self.alerts.appendleft(a)
        self._write(EVENTS_FILE, [self._stamp(ts), st.tag, typ, sev, msg, "RAISED"])

    def _clear(self, st, typ, ts):
        a = st.active.pop(typ, None)
        if a:
            a["active"] = False
            self._write(EVENTS_FILE, [self._stamp(ts), st.tag, typ, a["severity"], a["message"], "CLEARED"])

    def _cond(self, st, typ, cond, sev, msg, ts):
        on, off = st.counts.get(typ, (0, 0))
        on, off = (on + 1, 0) if cond else (0, off + 1)
        st.counts[typ] = (on, off)
        if cond and on >= CONFIRM_UPDATES and typ not in st.active:
            self._raise(st, typ, sev, msg, ts)
        elif (not cond) and off >= CLEAR_UPDATES and typ in st.active:
            self._clear(st, typ, ts)

    # ---------- main entry ----------
    def update(self, tag, vec, ts=None, truth=None):
        ts = time.time() if ts is None else ts
        with self.lock:
            st = self.tags.get(tag)
            if st is None:
                st = self.tags[tag] = TagState(tag, self.model)
            dt = min(max(ts - st.last_t, 0.1), 2.0) if st.last_t else 1.0   # cap: don't extrapolate across gaps
            est = st.engine.estimate(vec, dt=dt)
            st.last_t = st.last_seen = ts
            st.rssi = [round(float(v), 1) for v in vec]
            st.est, st.truth = est, truth
            if not st.online:
                st.online = True
                self._clear(st, "TAG_OFFLINE", ts)
            f = est["filtered"]
            if f is None:
                return None
            pos = np.asarray(f, dtype=float)
            st.pos, st.zone = pos, zone_of(pos)
            st.trail.append([round(float(pos[0]), 2), round(float(pos[1]), 2)])
            self._write(POS_FILE, [self._stamp(ts), tag, round(float(pos[0]), 2), round(float(pos[1]), 2), st.zone])
            self._rules(st, pos, ts)
            return pos

    def _rules(self, st, pos, ts):
        rule = TAGS.get(st.tag, DEFAULT_RULE)
        label = rule.get("label") or st.tag
        zone, ztype = st.zone, zone_type(st.zone)
        allowed, forb = rule.get("allowed"), rule.get("forbidden", [])
        banned = [z for z in ZONES if z in forb or (zone_type(z) == "restricted" and not (allowed is not None and z in allowed))]
        restricted = any(depth_inside(pos, z) > RESTRICT_MARGIN for z in banned)
        outside = (allowed is not None and not restricted and
                   min(dist_outside(pos, z) for z in allowed) > OUTSIDE_MARGIN)
        self._cond(st, "RESTRICTED_ZONE", restricted, "critical",
                   f"{label} entered restricted zone '{zone}'", ts)
        self._cond(st, "OUTSIDE_AUTHORISED", outside, "critical" if ztype == "exit" else "warning",
                   f"{label} is outside its authorised area (now in '{zone}')", ts)
        at_exit = ztype == "exit" and allowed is not None and zone not in allowed
        self._cond(st, "ASSET_AT_EXIT", at_exit, "critical",
                   f"{label} has reached '{zone}' - possible removal from site", ts)
        if rule.get("stationary"):
            moved, d = False, 0.0
            if st.anchor is None:
                st.n_seen += 1
                if st.n_seen > ANCHOR_WARMUP:
                    st.anchor_buf.append(pos)
                if len(st.anchor_buf) >= ANCHOR_SAMPLES:
                    st.anchor = np.mean(st.anchor_buf, axis=0)
            else:
                d = float(np.linalg.norm(pos - st.anchor))
                moved = d > MOVE_THRESHOLD
            self._cond(st, "ASSET_MOVED", moved, "critical",
                       f"{label} moved {d:.1f} m from its storage position", ts)

    def check_offline(self, now=None):
        now = time.time() if now is None else now
        with self.lock:
            for st in self.tags.values():
                if st.online and now - st.last_seen > OFFLINE_SEC:
                    st.online = False
                    rule = TAGS.get(st.tag, DEFAULT_RULE)
                    self._raise(st, "TAG_OFFLINE", "warning",
                                f"{rule.get('label') or st.tag} has not reported for {OFFLINE_SEC:.0f}s "
                                f"(last zone: {st.zone})", now)

    def rearm(self, tag):
        with self.lock:
            st = self.tags.get(tag)
            if not st:
                return False
            st.anchor, st.anchor_buf, st.n_seen = None, [], 0
            st.counts.pop("ASSET_MOVED", None)
            self._clear(st, "ASSET_MOVED", time.time())
            return True

    def latest(self, tag):
        with self.lock:
            st = self.tags.get(tag)
            return None if not st else {"rssi": st.rssi, "t": st.last_seen}

    def snapshot(self):
        now = time.time()
        with self.lock:
            tags = []
            for t, st in self.tags.items():
                rule = TAGS.get(t, DEFAULT_RULE)
                tags.append({
                    "id": t, "label": rule.get("label") or t, "kind": rule.get("kind", "asset"),
                    "pos": None if st.pos is None else [round(float(st.pos[0]), 2), round(float(st.pos[1]), 2)],
                    "zone": st.zone, "online": st.online, "age": round(now - st.last_seen, 1),
                    "alerts": sorted(st.active.keys()), "trail": list(st.trail),
                    "truth": None if st.truth is None else [round(float(st.truth[0]), 2), round(float(st.truth[1]), 2)],
                    "stationary": bool(rule.get("stationary")), "rssi": st.rssi,
                })
            alerts = [dict(a) for a in list(self.alerts)[:40]]
        return {"tags": tags, "alerts": alerts}
