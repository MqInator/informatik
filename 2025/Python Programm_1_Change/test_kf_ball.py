import numpy as np
import matplotlib.pyplot as plt

from KF_Ball import BallKalmanFilter
from konfig import KAMERA_SIGMA_POS_MM


def run_test():
    dt = 0.016
    steps = 300
    kf = BallKalmanFilter(dt, beta=0.5)

    wahr = np.zeros((steps, 4), dtype=float)
    wahr[0] = [0.0, 0.0, 500.0, 300.0]

    for i in range(1, steps):
        wahr[i, 0] = wahr[i - 1, 0] + wahr[i - 1, 2] * dt
        wahr[i, 1] = wahr[i - 1, 1] + wahr[i - 1, 3] * dt
        wahr[i, 2] = wahr[i - 1, 2] * np.exp(-0.5 * dt)
        wahr[i, 3] = wahr[i - 1, 3] * np.exp(-0.5 * dt)

    messen = wahr[:, :2] + np.random.normal(
        0.0,
        KAMERA_SIGMA_POS_MM,
        (steps, 2),
    )
    schaetzung = []

    for i, messung in enumerate(messen):
        if i == 0:
            kf.initialize(messung[0], messung[1])
        else:
            kf.predict(dt)
            kf.update(messung[0], messung[1])
        schaetzung.append(kf.zustand[:2].copy())

    schaetzung = np.array(schaetzung)
    plt.figure(figsize=(10, 6))
    plt.plot(wahr[:, 0], wahr[:, 1], "g-", label="Wahrheit")
    plt.scatter(messen[:, 0], messen[:, 1], c="r", marker="x", s=10, label="Kamera")
    plt.plot(schaetzung[:, 0], schaetzung[:, 1], "b-", label="KF-Schaetzung")
    plt.title("Kalman-Filter Ball (mm)")
    plt.xlabel("x [mm]")
    plt.ylabel("y [mm]")
    plt.legend()
    plt.grid(True)
    plt.axis("equal")
    plt.show()


if __name__ == "__main__":
    run_test()
