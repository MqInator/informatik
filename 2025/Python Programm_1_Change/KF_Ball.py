import numpy as np
from filterpy.kalman import KalmanFilter
from konfig import KAMERA_SIGMA_POS_MM
# Einheiten: Positionen in mm, Geschwindigkeiten in mm/s.

DT_STANDARD_S = 0.016
BETA_STANDARD = 0.5

# Tuning in mm/mm/s
Q_POSITION_MM2 = 0.04
Q_GESCHWINDIGKEIT_MM2_PRO_S2 = 4.0
R_KAMERA_MM2 = KAMERA_SIGMA_POS_MM ** 2
P_POSITION_START_MM2 = 1.0
P_GESCHWINDIGKEIT_START_MM2_PRO_S2 = 400.0

class BallKalmanFilter:
    def __init__(self, dt, beta):
        self.dt = dt
        self.beta = beta
        # Altes Vorgehen (Eigenimplementierung):
        # z = [x, y]; residuum = z - H*x;
        # S = H*P*H.T + R; K = P*H.T*inv(S);
        # x = x + K*residuum; P = (I-K*H)*P.
        # Predict: A wie unten, x=A*x, P=A*P*A.T+Q.
        self.kf = KalmanFilter(dim_x=4, dim_z=2)
        self.kf.F = self._baue_a(dt)
        self.kf.H = np.array([
            [1, 0, 0, 0],
            [0, 1, 0, 0],
        ])
        self.kf.Q = np.eye(4) * Q_POSITION_MM2
        self.kf.Q[2, 2] = Q_GESCHWINDIGKEIT_MM2_PRO_S2
        self.kf.Q[3, 3] = Q_GESCHWINDIGKEIT_MM2_PRO_S2
        self.kf.R = np.eye(2) * R_KAMERA_MM2
        self.kf.P = np.eye(4)
        self.kf.x = np.zeros(4)

        # Die Public-Attribute bleiben fuer vorhandene Aufrufer erhalten.
        self.H = self.kf.H
        self.Q = self.kf.Q
        self.R = self.kf.R
        self.P = self.kf.P
        self.zustand = self.kf.x

    def initialize(self, x, y):
        """Startet den Filter mit der ersten Messung"""
        self.kf.x = np.array([x, y, 0.0, 0.0], dtype=float)
        self.kf.P = np.diag([
            P_POSITION_START_MM2,
            P_POSITION_START_MM2,
            P_GESCHWINDIGKEIT_START_MM2_PRO_S2,
            P_GESCHWINDIGKEIT_START_MM2_PRO_S2,
        ])
        self.P = self.kf.P
        self.zustand = self.kf.x

    def _baue_a(self, dt):
        alpha = np.exp(-self.beta * dt)
        return np.array([
            [1, 0, dt, 0],
            [0, 1, 0, dt],
            [0, 0, alpha, 0],
            [0, 0, 0, alpha]
        ])

    def predict(self, dt=None):
        """Schritt 1: Vorhersage"""
        dt_verwendet = self.dt if dt is None else dt
        self.kf.F = self._baue_a(dt_verwendet)
        self.kf.predict()
        self.A = self.kf.F
        self.P = self.kf.P
        self.zustand = self.kf.x

    def update(self, x, y):
        """Schritt 2: Korrektur"""
        z = np.array([x, y], dtype=float)
        self.kf.update(z)
        self.P = self.kf.P
        self.zustand = self.kf.x
        return self.zustand