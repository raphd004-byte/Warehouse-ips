import numpy as np


class Kalman2D:
    """Constant-velocity Kalman filter that smooths the (x, y) track."""

    def __init__(self, q=0.05, r=2.0):
        self.q, self.r = q, r
        self.x = None
        self.P = np.eye(4) * 10

    def update(self, z, dt=1.0):
        z = np.asarray(z, dtype=float)
        if self.x is None:
            self.x = np.array([z[0], z[1], 0.0, 0.0])
            return z
        F = np.eye(4)
        F[0, 2] = F[1, 3] = dt
        H = np.zeros((2, 4))
        H[0, 0] = H[1, 1] = 1
        Q = np.eye(4) * self.q * dt
        R = np.eye(2) * self.r
        self.x = F @ self.x
        self.P = F @ self.P @ F.T + Q
        S = H @ self.P @ H.T + R
        K = self.P @ H.T @ np.linalg.inv(S)
        self.x = self.x + K @ (z - H @ self.x)
        self.P = (np.eye(4) - K @ H) @ self.P
        return self.x[:2].copy()
