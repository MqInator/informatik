import time

from geometrie import Pose
from KF_Ball import BallKalmanFilter
from KF_Roboter import RobotExtendedKalmanFilter
from konfig import (
    FELD_BREITE_FALLBACK_MM,
    FELD_LAENGE_FALLBACK_MM,
    TOR_BREITE_FALLBACK_MM,
    VISION_TIMEOUT_S,
)


class Roboter:
    def __init__(self, roboter_id, dt=0.016):
        self.roboter_id = roboter_id
        self.pose = Pose(0, 0, 0)
        self.filter = RobotExtendedKalmanFilter(dt)
        self.ist_aktiv = False
        self.zuletzt_gesehen = None
        self.letzte_t_capture = None
        self.roh_position = None

    def update_vision(self, x, y, orientierung, t_capture=None):
        self.roh_position = (float(x), float(y), float(orientierung))
        if not self.ist_aktiv:
            self.filter.initialize(x, y, orientierung)
            self.ist_aktiv = True
            dt = None
        elif t_capture is not None and self.letzte_t_capture is not None:
            dt = max(0.0, t_capture - self.letzte_t_capture)
        else:
            dt = None

        if dt is not None:
            self.filter.predict(dt)
        else:
            self.filter.predict()
        zustand = self.filter.update(x, y, orientierung)
        self.zuletzt_gesehen = time.monotonic()
        if t_capture is not None:
            self.letzte_t_capture = t_capture

        # Wichtig: Pose hat position.x und position.y
        self.pose.position.x = float(zustand[0])
        self.pose.position.y = float(zustand[1])
        self.pose.orientierung = float(zustand[2])

    def pruefe_timeout(self, jetzt, timeout=VISION_TIMEOUT_S):
        if self.ist_aktiv and self.zuletzt_gesehen is not None:
            if jetzt - self.zuletzt_gesehen > timeout:
                self.ist_aktiv = False


class Ball:
    def __init__(self, dt=0.016):
        self.pose = Pose(0, 0, 0)
        self.filter = BallKalmanFilter(dt, beta=0.5)
        self.ist_aktiv = False
        self.zuletzt_gesehen = None
        self.letzte_t_capture = None
        self.roh_position = None

    def update_vision(self, x, y, t_capture=None):
        self.roh_position = (float(x), float(y))
        if not self.ist_aktiv:
            self.filter.initialize(x, y)
            self.ist_aktiv = True
            dt = None
        elif t_capture is not None and self.letzte_t_capture is not None:
            dt = max(0.0, t_capture - self.letzte_t_capture)
        else:
            dt = None

        if dt is not None:
            self.filter.predict(dt)
        else:
            self.filter.predict()
        zustand = self.filter.update(x, y)
        self.zuletzt_gesehen = time.monotonic()
        if t_capture is not None:
            self.letzte_t_capture = t_capture

        # Wichtig: Pose hat position.x und position.y
        self.pose.position.x = float(zustand[0])
        self.pose.position.y = float(zustand[1])

    def pruefe_timeout(self, jetzt, timeout=VISION_TIMEOUT_S):
        if self.ist_aktiv and self.zuletzt_gesehen is not None:
            if jetzt - self.zuletzt_gesehen > timeout:
                self.ist_aktiv = False


class WeltModell:
    def __init__(self):
        self.roboter_heim = {i: Roboter(i) for i in range(16)}
        self.roboter_gast = {i: Roboter(i) for i in range(16)}
        self.ball = Ball()
        self.feld_geometrie = None
        print("WeltModell mit Kalman-Filtern bereit!")

    def verarbeite_vision_daten(self, vision_daten):
        if vision_daten.ball is not None:
            x, y = vision_daten.ball
            self.ball.update_vision(x, y, vision_daten.t_capture)

        for team, roboter_liste in (
            ("gelb", vision_daten.roboter_gelb),
            ("blau", vision_daten.roboter_blau),
        ):
            ziel = self.roboter_heim if team == "gelb" else self.roboter_gast
            for roboter_id, (x, y, phi) in roboter_liste.items():
                if roboter_id in ziel:
                    ziel[roboter_id].update_vision(
                        x,
                        y,
                        phi,
                        vision_daten.t_capture,
                    )

    def setze_geometrie(self, geometrie):
        if geometrie is not None:
            self.feld_geometrie = dict(geometrie)

    def hole_feldmasse(self):
        if self.feld_geometrie is not None:
            return {
                "feld_laenge": self.feld_geometrie.get(
                    "feld_laenge",
                    FELD_LAENGE_FALLBACK_MM,
                ),
                "feld_breite": self.feld_geometrie.get(
                    "feld_breite",
                    FELD_BREITE_FALLBACK_MM,
                ),
                "tor_breite": self.feld_geometrie.get(
                    "tor_breite",
                    TOR_BREITE_FALLBACK_MM,
                ),
                "strafraumtiefe": self.feld_geometrie.get("strafraumtiefe"),
                "strafraumbreite": self.feld_geometrie.get("strafraumbreite"),
            }
        return {
            "feld_laenge": FELD_LAENGE_FALLBACK_MM,
            "feld_breite": FELD_BREITE_FALLBACK_MM,
            "tor_breite": TOR_BREITE_FALLBACK_MM,
            "strafraumtiefe": None,
            "strafraumbreite": None,
        }

    def pruefe_timeout(self, jetzt=None, timeout=VISION_TIMEOUT_S):
        wenn = time.monotonic() if jetzt is None else jetzt
        self.ball.pruefe_timeout(wenn, timeout)
        for roboter in list(self.roboter_heim.values()) + list(self.roboter_gast.values()):
            roboter.pruefe_timeout(wenn, timeout)

    def filter_zustaende(self):
        zustand = {}
        for team, roboterliste in (
            ("gelb", self.roboter_heim),
            ("blau", self.roboter_gast),
        ):
            for roboter_id, roboter in roboterliste.items():
                for index, name in enumerate(
                    ("x_mm", "y_mm", "psi_rad", "theta_rad", "v_mm_s")
                ):
                    zustand[f"{team}_{roboter_id}.{name}"] = (
                        float(roboter.filter.zustand[index])
                    )
        for index, name in enumerate(
            ("x_mm", "y_mm", "vx_mm_s", "vy_mm_s")
        ):
            zustand[f"ball.{name}"] = float(self.ball.filter.zustand[index])
        return zustand