import time
import math
import argparse
import sys

from Kommunikation import KommunikationGrSim
from WeltModell import WeltModell
from konfig import (
    VM_IP,
    ROBOTER_ID,
    TEAM_GELB,
    DEBUG,
    GUI_SENDEN,
    DEBUG_LOGDATEI,
)
from Debug import Debugger, NullDebugger
from GuiKommunikation import GuiSender


# --- Konfiguration ---
SCHLEIFENZEIT = 0.016  # ca. 60 Hz

# Reglerwerte
KP_LINEAR = 1.4
MAX_V_MMS = 500.0      # 500 mm/s = 0.5 m/s
ABSTAND_STOPP = 120.0  # mm
# ---------------------


def global_zu_lokal(vx_g, vy_g, phi):
    """
    Wandelt globale Feldgeschwindigkeit in lokale Roboter-Geschwindigkeit um.
    """
    vx_l = vx_g * math.cos(phi) + vy_g * math.sin(phi)
    vy_l = -vx_g * math.sin(phi) + vy_g * math.cos(phi)
    return vx_l, vy_l


def begrenze_geschwindigkeit(vx, vy, max_v):
    betrag = math.hypot(vx, vy)

    if betrag > max_v:
        faktor = max_v / betrag
        vx *= faktor
        vy *= faktor

    return vx, vy


def erstelle_gui_daten(
    welt,
    vision_daten,
    kommando,
    ziel,
    feldmasse,
    zykluszeit,
    t_capture,
    zeitmetriken,
    paketanzahl,
    verworfene,
):
    ball_roh = None
    if welt.ball.roh_position is not None:
        ball_roh = {
            "x": welt.ball.roh_position[0],
            "y": welt.ball.roh_position[1],
        }
    eigene = {}
    gegner = {}
    for roboter_id, roboter in (
        welt.roboter_heim if TEAM_GELB else welt.roboter_gast
    ).items():
        if not roboter.ist_aktiv:
            continue
        zustand = roboter.filter.zustand
        roh = None
        if roboter.roh_position is not None:
            roh = {
                "x": roboter.roh_position[0],
                "y": roboter.roh_position[1],
                "phi": roboter.roh_position[2],
            }
        eigene[str(roboter_id)] = {
            "roh": roh,
            "filtered": {
                "pose": {
                    "x": roboter.pose.position.x,
                    "y": roboter.pose.position.y,
                    "phi": roboter.pose.orientierung,
                },
                "speed": {
                    "v": float(zustand[4]),
                },
            },
            "ist_aktiv": roboter.ist_aktiv,
        }

    for roboter_id, roboter in (
        welt.roboter_gast if TEAM_GELB else welt.roboter_heim
    ).items():
        if not roboter.ist_aktiv:
            continue
        zustand = roboter.filter.zustand
        gegner[str(roboter_id)] = {
            "filtered": {
                "pose": {
                    "x": roboter.pose.position.x,
                    "y": roboter.pose.position.y,
                    "phi": roboter.pose.orientierung,
                },
                "speed": {"v": float(zustand[4])},
            },
            "ist_aktiv": roboter.ist_aktiv,
        }

    ball_zustand = welt.ball.filter.zustand
    alter = None
    if t_capture is not None:
        alter = max(0.0, time.time() - t_capture)

    return {
        "timestamp": time.time(),
        "zykluszeit_s": zykluszeit,
        "vision_age_s": alter,
        "paketanzahl": paketanzahl,
        "verworfen_pakete": verworfene,
        "zeiten_s": zeitmetriken,
        "ball": {
            "raw": ball_roh,
            "filtered": {
                "position": {
                    "x": welt.ball.pose.position.x,
                    "y": welt.ball.pose.position.y,
                },
                "speed": {
                    "vx": float(ball_zustand[2]),
                    "vy": float(ball_zustand[3]),
                },
            },
            "ist_aktiv": welt.ball.ist_aktiv,
        },
        "eigene_roboter": eigene,
        "gegnerische_roboter": gegner,
        "befehle": {
            str(ROBOTER_ID): {
                "vx": kommando["vx"],
                "vy": kommando["vy"],
                "v_phi": kommando["v_phi"],
            }
        },
        "ziel": ziel,
        "aktives_verhalten": "BallHolen",
        "aktive_bewegung": "Zum_Ball_Fahren",
        "feldgeometrie": feldmasse,
        "einheiten": {
            "position": "mm",
            "geschwindigkeit": "mm/s",
            "winkel": "rad",
        },
    }


def run_hauptprogramm(debug=False):
    print("Test: Roboter fährt nur zur Ballposition.")

    kom = KommunikationGrSim(vm_ip=VM_IP)
    welt = WeltModell()
    debug_instanz = (
        Debugger(SCHLEIFENZEIT, logdatei=DEBUG_LOGDATEI)
        if debug
        else NullDebugger()
    )
    gui_sender = (
        GuiSender()
        if (debug or GUI_SENDEN)
        else None
    )

    letzte_debug_ausgabe = 0.0
    letzte_ball_vision_position = None
    vorherige_filtered_pose = {}
    vorherige_ball_pose = None
    vorheriger_aktiv = {
        "ball": False,
        f"roboter_{ROBOTER_ID}": False,
    }
    ziel = None

    try:
        while True:
            start_monoton = time.perf_counter()
            start_wall = time.time()
            debug_instanz.messe_start("gesamt")

            # -----------------------------
            # 1. Vision-Daten empfangen
            # -----------------------------
            debug_instanz.messe_start("empfang")
            vision_daten = kom.empfange_pakete()
            debug_instanz.messe_ende("empfang")
            if vision_daten is not None:
                debug_instanz.messe_start("filter")
                welt.verarbeite_vision_daten(vision_daten)
                debug_instanz.messe_ende("filter")

                if vision_daten.ball is not None:
                    letzte_ball_vision_position = vision_daten.ball

            geometrie = kom.hole_geometrie()
            if geometrie is not None:
                welt.setze_geometrie(geometrie)

            welt.pruefe_timeout()

            roboter_dict = welt.roboter_heim if TEAM_GELB else welt.roboter_gast
            roboter = roboter_dict[ROBOTER_ID]
            ball = welt.ball

            vx_mms = 0.0
            vy_mms = 0.0
            vphi = 0.0

            # -----------------------------
            # 2. Nur zum Ball fahren
            # -----------------------------
            debug_instanz.messe_start("regelung")
            if ball.ist_aktiv and roboter.ist_aktiv:
                rob_pos = roboter.pose.position
                ball_pos = ball.pose.position
                phi = roboter.pose.orientierung

                dx = ball_pos.x - rob_pos.x
                dy = ball_pos.y - rob_pos.y

                abstand = math.hypot(dx, dy)

                if abstand > ABSTAND_STOPP:
                    # P-Regler im globalen Koordinatensystem
                    vx_global = dx * KP_LINEAR
                    vy_global = dy * KP_LINEAR

                    # Geschwindigkeit begrenzen
                    vx_global, vy_global = begrenze_geschwindigkeit(
                        vx_global,
                        vy_global,
                        MAX_V_MMS
                    )

                    # In lokale Roboterkoordinaten umrechnen
                    vx_mms, vy_mms = global_zu_lokal(
                        vx_global,
                        vy_global,
                        phi
                    )

                    # keine Drehung
                    vphi = 0.0
                else:
                    vx_mms = 0.0
                    vy_mms = 0.0
                    vphi = 0.0

                ziel = {
                    "x": ball_pos.x,
                    "y": ball_pos.y,
                    "phi": 0.0,
                }
            debug_instanz.messe_ende("regelung")

            # -----------------------------
            # 3. Befehl senden
            # -----------------------------
            kom.sende_roboter_befehl(
                ROBOTER_ID,
                vx_mms / 1000.0,  # mm/s -> m/s
                vy_mms / 1000.0,
                vphi,
                team_gelb=TEAM_GELB
            )

            # -----------------------------
            # 4. Debug-/GUI-Daten
            # -----------------------------
            zykluszeit = time.perf_counter() - start_monoton
            feldmasse = welt.hole_feldmasse()
            kommando = {
                "vx": vx_mms,
                "vy": vy_mms,
                "v_phi": vphi,
            }
            t_capture = (
                vision_daten.t_capture
                if vision_daten is not None
                else None
            )

            if debug:
                if vorheriger_aktiv["ball"] and not ball.ist_aktiv:
                    debug_instanz.warnung("timeout_ball", "Ball-Vision-Timeout")
                vorheriger_aktiv["ball"] = ball.ist_aktiv
                roboter_schluessel = f"roboter_{ROBOTER_ID}"
                if (
                    vorheriger_aktiv[roboter_schluessel]
                    and not roboter.ist_aktiv
                ):
                    debug_instanz.warnung(
                        "timeout_roboter",
                        f"Roboter {ROBOTER_ID}-Vision-Timeout",
                    )
                vorheriger_aktiv[roboter_schluessel] = roboter.ist_aktiv
                if ball.ist_aktiv:
                    jetzt_ball = (ball.pose.position.x, ball.pose.position.y)
                    if vorherige_ball_pose is not None:
                        sprung_ball = math.hypot(
                            jetzt_ball[0] - vorherige_ball_pose[0],
                            jetzt_ball[1] - vorherige_ball_pose[1],
                        )
                        if sprung_ball > 150.0:
                            debug_instanz.warnung(
                                "positionssprung_ball",
                                f"Ball: Sprung {sprung_ball:.1f} mm",
                            )
                    vorherige_ball_pose = jetzt_ball
                if roboter.ist_aktiv:
                    sprung = 0.0
                    vorher = vorherige_filtered_pose.get(ROBOTER_ID)
                    jetzt_pose = (roboter.pose.position.x, roboter.pose.position.y)
                    if vorher is not None:
                        sprung = math.hypot(
                            jetzt_pose[0] - vorher[0],
                            jetzt_pose[1] - vorher[1],
                        )
                    vorherige_filtered_pose[ROBOTER_ID] = jetzt_pose
                    if sprung > 150.0:
                        debug_instanz.warnung(
                            "positionssprung",
                            f"Roboter {ROBOTER_ID}: Sprung {sprung:.1f} mm",
                        )

                debug_instanz.pruefe_zustand(
                    welt,
                    {ROBOTER_ID: kommando},
                    feldmasse,
                )

            gui_daten = None
            if gui_sender is not None:
                gui_daten = erstelle_gui_daten(
                    welt,
                    vision_daten,
                    kommando,
                    ziel,
                    feldmasse,
                    zykluszeit,
                    t_capture,
                    {},
                    kom.letzte_paketanzahl,
                    kom.letzte_verworfen_paketanzahl,
                )
                debug_instanz.messe_start("gui_senden")
                gui_sender.senden(gui_daten)
                debug_instanz.messe_ende("gui_senden")

            if debug and gui_daten is not None:
                debug_instanz.konsolen_ausgabe(gui_daten, None)
                debug_instanz.log_gepuffert(gui_daten)

            if debug:
                zykluszeit_nach_send = time.perf_counter() - start_monoton
                debug_instanz.messe_ende("gesamt")
                debug_instanz.zyklus_ende(
                    zykluszeit_nach_send,
                    kom.letzte_paketanzahl,
                    kom.letzte_verworfen_paketanzahl,
                )
                if zykluszeit_nach_send > SCHLEIFENZEIT * 1.5:
                    debug_instanz.warnung(
                        "zykluszeit",
                        f"Zyklus {zykluszeit_nach_send*1000:.1f} ms "
                        f"über {SCHLEIFENZEIT*1000:.1f} ms",
                    )

            verstrichene_zeit = time.perf_counter() - start_monoton
            time.sleep(max(0.0, SCHLEIFENZEIT - verstrichene_zeit))

    except KeyboardInterrupt:
        kom.sende_roboter_befehl(
            ROBOTER_ID,
            0.0,
            0.0,
            0.0,
            team_gelb=TEAM_GELB
        )
        print("\nProgramm beendet. Roboter gestoppt.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--debug", action="store_true")
    args = parser.parse_args()
    debug = args.debug or DEBUG
    run_hauptprogramm(debug=debug)