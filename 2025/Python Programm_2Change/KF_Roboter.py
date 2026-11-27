import numpy as np
import math
from filterpy.kalman import ExtendedKalmanFilter

from konfig import KAMERA_SIGMA_POS_MM, KAMERA_SIGMA_PHI_GRAD

from geometrie import normalisiere_winkel


# Einheiten: Positionen in mm, Geschwindigkeiten in mm/s, Winkel in rad.
DT_STANDARD_S = 0.016

Q_POS_MM2 = 0.04
Q_PSI_RAD2 = 0.000004
Q_THETA_RAD2 = 0.0001
Q_GESCHWINDIGKEIT_MM2_PRO_S2 = 4.0

R_KAMERA_MM2 = KAMERA_SIGMA_POS_MM ** 2
R_PSI_RAD2 = (KAMERA_SIGMA_PHI_GRAD * math.pi / 180.0) ** 2

P_POS_START_MM2 = 1.0
P_PSI_START_RAD2 = R_PSI_RAD2
P_THETA_START_RAD2 = 0.01
P_GESCHWINDIGKEIT_START_MM2_PRO_S2 = 400.0


class RobotExtendedKalmanFilter:
    def __init__(self, dt):
        self.dt = dt
        # Altes Vorgehen (Eigenimplementierung):
        # f: x += v*cos(theta)*dt, y += v*sin(theta)*dt;
        # residuum = z-H*x, psi-Residuum auf [-pi,pi];
        # K=P*H.T*inv(H*P*H.T+R); x=x+K*residuum;
        # P=(I-K*H)*P.
        self.ekf = ExtendedKalmanFilter(dim_x=5, dim_z=3)
        self.ekf.x = np.zeros(5)
        self.ekf.P = np.diag([
            P_POS_START_MM2,
            P_POS_START_MM2,
            P_PSI_START_RAD2,
            P_THETA_START_RAD2,
            P_GESCHWINDIGKEIT_START_MM2_PRO_S2,
        ])
        self.ekf.Q = np.diag([
            Q_POS_MM2,
            Q_POS_MM2,
            Q_PSI_RAD2,
            Q_THETA_RAD2,
            Q_GESCHWINDIGKEIT_MM2_PRO_S2,
        ])
        self.ekf.R = np.diag([
            R_KAMERA_MM2,
            R_KAMERA_MM2,
            R_PSI_RAD2,
        ])
        self.ekf.H = np.array([
            [1, 0, 0, 0, 0],
            [0, 1, 0, 0, 0],
            [0, 0, 1, 0, 0],
        ])
        self.ekf.B = np.zeros((5, 1))
        self.ekf.predict_x = self._predict_x

        self.zustand = self.ekf.x
        self.P = self.ekf.P
        self.Q = self.ekf.Q
        self.R = self.ekf.R
        self.H = self.ekf.H

    def initialize(self, x, y, phi):
        """Startet mit [x_mm, y_mm, psi_rad] von der Kamera."""
        self.ekf.x = np.array([
            x,
            y,
            normalisiere_winkel(phi),
            0.0,
            0.0,
        ], dtype=float)
        self.ekf.P = np.diag([
            P_POS_START_MM2,
            P_POS_START_MM2,
            P_PSI_START_RAD2,
            P_THETA_START_RAD2,
            P_GESCHWINDIGKEIT_START_MM2_PRO_S2,
        ])
        self.zustand = self.ekf.x
        self.P = self.ekf.P

    def _predict_x(self, u=0):
        dt = getattr(self, "_predict_dt", self.dt)
        x, y, psi, theta, v = self.ekf.x
        self.ekf.x = np.array([
            x + v * np.cos(theta) * dt,
            y + v * np.sin(theta) * dt,
            normalisiere_winkel(psi),
            normalisiere_winkel(theta),
            v,
        ], dtype=float)

    def predict(self, dt=None):
        """Schritt 1: Vorhersage mit nichtlinearer Physik."""
        dt_verwendet = self.dt if dt is None else dt
        self._predict_dt = dt_verwendet
        x, y, psi, theta, v = self.ekf.x
        self.ekf.F = np.array([
            [1, 0, 0, -v * np.sin(theta) * dt_verwendet, np.cos(theta) * dt_verwendet],
            [0, 1, 0,  v * np.cos(theta) * dt_verwendet, np.sin(theta) * dt_verwendet],
            [0, 0, 1,  0,                                  0],
            [0, 0, 0,  1,                                  0],
            [0, 0, 0,  0,                                  1],
        ])
        self.ekf.predict()
        self.zustand = self.ekf.x
        self.P = self.ekf.P

    def _messfunktion(self, x):
        return np.array([x[0], x[1], x[2]], dtype=float)

    def _mess_jacobian(self, x):
        return np.array([
            [1, 0, 0, 0, 0],
            [0, 1, 0, 0, 0],
            [0, 0, 1, 0, 0],
        ], dtype=float)

    @staticmethod
    def _residuum_mit_winkel(z, hx):
        residuum = z - hx
        residuum[2] = normalisiere_winkel(residuum[2])
        return residuum

    def update(self, x, y, phi):
        """Schritt 2: Korrektur mit Kamera [x_mm, y_mm, psi_rad]."""
        z = np.array([x, y, normalisiere_winkel(phi)], dtype=float)
        self.ekf.update(
            z,
            HJacobian=self._mess_jacobian,
            Hx=self._messfunktion,
            residual=self._residuum_mit_winkel,
        )
        self.ekf.x[2] = normalisiere_winkel(self.ekf.x[2])
        self.zustand = self.ekf.x
        self.P = self.ekf.P
        return self.zustand
