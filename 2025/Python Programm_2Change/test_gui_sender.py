import math
import time

from GuiKommunikation import GuiSender


def main(dauer_s=10.0):
    sender = GuiSender()
    ende = time.monotonic() + dauer_s
    print(
        f"Sende simulierte Debug-Daten fuer {dauer_s:g} s "
        "an die C#-GUI."
    )

    index = 0
    while time.monotonic() < ende:
        winkel = index * 0.05
        ball_x = 1500.0 * math.cos(winkel)
        ball_y = 1500.0 * math.sin(winkel)
        roboter_x = 2000.0 * math.cos(winkel)
        roboter_y = 2000.0 * math.sin(winkel)

        paket = {
            "timestamp": time.time(),
            "zykluszeit_s": 0.016,
            "vision_age_s": 0.02,
            "paketanzahl": 4,
            "verworfen_pakete": 0,
            "zeiten_s": {},
            "ball": {
                "raw": {"x": ball_x, "y": ball_y},
                "filtered": {
                    "position": {"x": ball_x, "y": ball_y},
                    "speed": {"vx": 500.0, "vy": 300.0},
                },
                "ist_aktiv": True,
            },
            "eigene_roboter": {
                "0": {
                    "roh": {
                        "x": roboter_x,
                        "y": roboter_y,
                        "phi": winkel,
                    },
                    "filtered": {
                        "pose": {
                            "x": roboter_x,
                            "y": roboter_y,
                            "phi": winkel,
                        },
                        "speed": {"v": 500.0},
                    },
                    "ist_aktiv": True,
                },
                "1": {
                    "filtered": {
                        "pose": {
                            "x": -roboter_x,
                            "y": roboter_y,
                            "phi": -winkel,
                        },
                        "speed": {"v": 250.0},
                    },
                    "ist_aktiv": True,
                },
            },
            "gegnerische_roboter": {
                "5": {
                    "filtered": {
                        "pose": {
                            "x": -1500.0,
                            "y": 500.0,
                            "phi": 1.57,
                        },
                        "speed": {"v": 400.0},
                    },
                    "ist_aktiv": True,
                }
            },
            "befehle": {
                "0": {"vx": 300.0, "vy": 100.0, "v_phi": 0.2}
            },
            "ziel": {
                "x": ball_x,
                "y": ball_y,
                "phi": 0.0,
            },
            "aktives_verhalten": "BallHolen",
            "aktive_bewegung": "Zum_Ball_Fahren",
            "feldgeometrie": {
                "feld_laenge": 9000.0,
                "feld_breite": 6000.0,
                "tor_breite": 1000.0,
            },
            "einheiten": {
                "position": "mm",
                "geschwindigkeit": "mm/s",
                "winkel": "rad",
            },
        }
        sender.senden(paket)
        index += 1
        time.sleep(1.0 / 30.0)

    sender.schliesse()
    print("Simulation beendet.")


if __name__ == "__main__":
    main()
