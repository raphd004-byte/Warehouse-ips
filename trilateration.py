import numpy as np
from scipy.optimize import least_squares
from config import AP_XY, A_REF, PATH_LOSS_N, MISSING_RSSI, AREA


def rssi_to_distance(rssi, a=A_REF, n=PATH_LOSS_N):
    """Invert the log-distance path-loss model."""
    return 10 ** ((a - np.asarray(rssi)) / (10 * n))


def trilaterate(rssi):
    """Weighted least-squares position from >=3 heard APs. Returns (x, y) or None."""
    rssi = np.asarray(rssi, dtype=float)
    mask = rssi > MISSING_RSSI + 1
    if mask.sum() < 3:
        return None
    P = AP_XY[mask]
    d = rssi_to_distance(rssi[mask])
    w = 1.0 / np.maximum(d, 1.0)          # nearer APs are more trustworthy
    x0 = (P * w[:, None]).sum(0) / w.sum()  # weighted centroid as start point

    def residual(p):
        return (np.hypot(P[:, 0] - p[0], P[:, 1] - p[1]) - d) * w

    sol = least_squares(residual, x0, bounds=([0, 0], [AREA[0], AREA[1]]))
    return sol.x
