import math
import numpy as np
import matplotlib.pyplot as plt

from KF_Roboter import RobotExtendedKalmanFilter
from geometrie import normalisiere_winkel
from konfig import KAMERA_SIGMA_POS_MM, KAMERA_SIGMA_PHI_GRAD


def run_robot_test():
    dt = 0.016
    steps = 300
    ekf = RobotExtendedKalmanFilter(dt)

    wahr_x = 0.0
    wahr_y = 0.0
    theta = math.radians(45.0)
    psi = 0.0
    geschwindigkeit = 500.0

    wahr_pfad = []
    mess_pfad = []
    schaetz_pfad = []
    sigma_phi = math.radians(KAMERA_SIGMA_PHI_GRAD)

    for i in range(steps):
        wahr_x += geschwindigkeit * math.cos(theta) * dt
        wahr_y += geschwindigkeit * math.sin(theta) * dt
        wahr_pfad.append([wahr_x, wahr_y])

        mess_x = wahr_x + np.random.normal(0.0, KAMERA_SIGMA_POS_MM)
        mess_y = wahr_y + np.random.normal(0.0, KAMERA_SIGMA_POS_MM)
        mess_phi = normalisiere_winkel(psi + np.random.normal(0.0, sigma_phi))
        mess_pfad.append([mess_x, mess_y])

        if i == 0:
            ekf.initialize(mess_x, mess_y, mess_phi)
        else:
            ekf.predict(dt)
            ekf.update(mess_x, mess_y, mess_phi)
        schaetz_pfad.append([ekf.zustand[0], ekf.zustand[1]])

    wahr_pfad = np.array(wahr_pfad)
    mess_pfad = np.array(mess_pfad)
    schaetz_pfad = np.array(schaetz_pfad)

    plt.figure(figsize=(8, 8))
    plt.plot(wahr_pfad[:, 0], wahr_pfad[:, 1], "g-", label="Wahrheit")
    plt.scatter(mess_pfad[:, 0], mess_pfad[:, 1], c="r", s=8, alpha=0.35, label="Kamera")
    plt.plot(schaetz_pfad[:, 0], schaetz_pfad[:, 1], "b-", label="EKF")
    plt.title("Roboter-EKF (mm)")
    plt.xlabel("x [mm]")
    plt.ylabel("y [mm]")
    plt.axis("equal")
    plt.grid(True)
    plt.legend()
    plt.show()


if __name__ == "__main__":
    run_robot_test()
