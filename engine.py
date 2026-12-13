"""Combines RSSI smoothing, trilateration, ML fingerprinting, hybrid fusion and Kalman filtering."""
import os
from collections import deque
import numpy as np
import joblib
from config import MODEL_FILE, MISSING_RSSI, HYBRID_ML_WEIGHT
from trilateration import trilaterate
from filters import Kalman2D


class PositioningEngine:
    def __init__(self, model_path=MODEL_FILE, smooth=3, model=None, q=0.05, r=2.0):
        if model is not None:
            self.model = model
        else:
            self.model = joblib.load(model_path) if os.path.exists(model_path) else None
        if self.model is not None and hasattr(self.model, "n_jobs"):
            self.model.n_jobs = 1  # single-sample predictions are faster without parallel workers
        self.buf = deque(maxlen=smooth)
        self.kf = Kalman2D(q, r)

    def predict_raw(self, v):
        """Stateless estimates from one RSSI vector."""
        v = np.asarray(v, dtype=float)
        tri = trilaterate(v)
        ml = self.model.predict(v.reshape(1, -1))[0] if self.model is not None else None
        if ml is not None and tri is not None:
            hyb = HYBRID_ML_WEIGHT * ml + (1 - HYBRID_ML_WEIGHT) * tri
        else:
            hyb = ml if ml is not None else tri
        return {"trilateration": tri, "ml": ml, "hybrid": hyb}

    def _smooth(self, v):
        self.buf.append(np.asarray(v, dtype=float))
        arr = np.array(self.buf)
        valid = arr > MISSING_RSSI + 1
        cnt = valid.sum(0)
        mean = np.where(cnt > 0, (arr * valid).sum(0) / np.maximum(cnt, 1), MISSING_RSSI)
        return mean

    def estimate(self, v, dt=1.0):
        """Live estimate: RSSI moving average -> methods -> Kalman filter."""
        est = self.predict_raw(self._smooth(v))
        base = est["hybrid"]
        est["filtered"] = self.kf.update(base, dt) if base is not None else None
        return est
