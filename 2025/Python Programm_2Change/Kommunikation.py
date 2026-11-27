import os
import socket
import struct
import sys
import time
from collections import deque
from dataclasses import dataclass

from google.protobuf.message import DecodeError

from konfig import (
    ANZAHL_KAMERAS,
    COMMAND_PORT,
    CONFIDENCE_SCHWELLWERT,
    GEOMETRIE_PAKET_MIN_BYTES,
    VM_IP,
    VISION_MULTICAST_IP,
    VISION_PORT,
)

sys.path.append(os.path.join(os.path.dirname(__file__), "protos"))

import ssl_vision_wrapper_pb2 as SSL_WrapperPacket
import grSim_Packet_pb2 as grSim_Packet


@dataclass
class VisionDaten:
    ball: tuple[float, float] | None
    roboter_gelb: dict[int, tuple[float, float, float]]
    roboter_blau: dict[int, tuple[float, float, float]]
    t_capture: float | None


class KommunikationGrSim:
    def __init__(
        self,
        vm_ip=VM_IP,
        vision_port=VISION_PORT,
        command_port=COMMAND_PORT,
        confidence_schwelle=CONFIDENCE_SCHWELLWERT,
    ):
        self.vm_ip = vm_ip
        self.confidence_schwelle = confidence_schwelle
        self._geometrie = None
        self.geometrie_bekannt = False
        self._grosses_paket_eingelesen = False
        self._positionspakete = deque(maxlen=ANZAHL_KAMERAS)
        self.letzte_paketanzahl = 0
        self.letzte_verworfen_paketanzahl = 0

        self.recv_sock = socket.socket(
            socket.AF_INET,
            socket.SOCK_DGRAM,
            socket.IPPROTO_UDP,
        )
        self.recv_sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        self.recv_sock.bind(("", vision_port))
        self.recv_sock.setblocking(False)

        mreq = struct.pack(
            "4sl",
            socket.inet_aton(VISION_MULTICAST_IP),
            socket.INADDR_ANY,
        )
        self.recv_sock.setsockopt(
            socket.IPPROTO_IP,
            socket.IP_ADD_MEMBERSHIP,
            mreq,
        )

        self.send_sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        self.grsim_addr = (self.vm_ip, command_port)

        print("Kommunikation bereit.")
        print(f"Vision-Port: {vision_port}")
        print(f"Command-Ziel: {self.vm_ip}:{command_port}")

    @staticmethod
    def _geometrie_tag(data):
        return bool(data) and data[0] == 0x12

    @staticmethod
    def _detection_tag(data):
        return bool(data) and data[0] == 0x0A

    def empfange_pakete(self) -> VisionDaten | None:
        hat_neues_positionspaket = False
        eingang_pakete = 0
        verworfene_pakete = 0

        # Socket vollständig leeren, aber rohe Positionspakete nur begrenzt speichern.
        while True:
            try:
                data, _ = self.recv_sock.recvfrom(65536)
            except BlockingIOError:
                break
            eingang_pakete += 1

            ist_geometrie = self._geometrie_tag(data)
            ist_detection = self._detection_tag(data)

            if ist_geometrie:
                if not self._grosses_paket_eingelesen:
                    packet = SSL_WrapperPacket.SSL_WrapperPacket()
                    try:
                        packet.ParseFromString(data)
                    except DecodeError as exc:
                        verworfene_pakete += 1
                        print(
                            f"Ungueltiges Geometrie-Paket ignoriert: {exc}",
                            file=sys.stderr,
                        )
                        continue
                    if packet.HasField("geometry"):
                        geometrie = self._lese_geometrie(packet)
                        if geometrie is not None:
                            self._geometrie = geometrie
                            self.geometrie_bekannt = True
                            self._grosses_paket_eingelesen = True
                continue

            if ist_detection:
                # Auch große Detection-Pakete nie als Geometrie verwerfen.
                self._positionspakete.append(data)
                hat_neues_positionspaket = True
                continue

            # Unbekanntes großes Paket: nur vor dem ersten Geometrieempfang parsen.
            if (
                len(data) >= GEOMETRIE_PAKET_MIN_BYTES
                and not self._grosses_paket_eingelesen
            ):
                packet = SSL_WrapperPacket.SSL_WrapperPacket()
                try:
                    packet.ParseFromString(data)
                except DecodeError as exc:
                    verworfene_pakete += 1
                    print(
                        f"Ungueltiges Vision-Paket ignoriert: {exc}",
                        file=sys.stderr,
                    )
                    continue
                if packet.HasField("geometry"):
                    geometrie = self._lese_geometrie(packet)
                    if geometrie is not None:
                        self._geometrie = geometrie
                        self.geometrie_bekannt = True
                        self._grosses_paket_eingelesen = True
                if packet.HasField("detection"):
                    self._positionspakete.append(data)
                    hat_neues_positionspaket = True

        if not hat_neues_positionspaket:
            self.letzte_paketanzahl = eingang_pakete
            self.letzte_verworfen_paketanzahl = verworfene_pakete
            return None

        daten = {
            "ball": None,
            "gelb": {},
            "blau": {},
        }
        t_capture_neueste = None

        # Nur die letzten rohen Positionspakete werden jetzt genau einmal geparst.
        positionspakete = tuple(self._positionspakete)
        self._positionspakete.clear()
        for data in positionspakete:
            packet = SSL_WrapperPacket.SSL_WrapperPacket()
            try:
                packet.ParseFromString(data)
            except DecodeError as exc:
                verworfene_pakete += 1
                print(
                    f"Ungueltiges Vision-Paket ignoriert: {exc}",
                    file=sys.stderr,
                )
                continue

            if packet.HasField("detection"):
                self._lese_detection(packet, daten)
                t_capture = float(packet.detection.t_capture)
                if t_capture_neueste is None or t_capture > t_capture_neueste:
                    t_capture_neueste = t_capture

        self.letzte_paketanzahl = eingang_pakete
        self.letzte_verworfen_paketanzahl = verworfene_pakete
        ball = daten["ball"][2] if daten["ball"] is not None else None
        gelb = {
            roboter_id: kandidat[2]
            for roboter_id, kandidat in daten["gelb"].items()
        }
        blau = {
            roboter_id: kandidat[2]
            for roboter_id, kandidat in daten["blau"].items()
        }
        return VisionDaten(
            ball=ball,
            roboter_gelb=gelb,
            roboter_blau=blau,
            t_capture=t_capture_neueste,
        )

    def _lese_detection(self, paket, daten):
        detection = paket.detection
        t_capture = float(detection.t_capture)

        for ball in detection.balls:
            confidence = float(ball.confidence)
            if confidence < self.confidence_schwelle:
                continue
            kandidat = (
                confidence,
                t_capture,
                (float(ball.x), float(ball.y)),
            )
            self._ersetze_kandidat_einfache_map(daten, "ball", kandidat)

        for feld_name, roboter_liste in (
            ("gelb", detection.robots_yellow),
            ("blau", detection.robots_blue),
        ):
            for roboter in roboter_liste:
                if not roboter.HasField("robot_id"):
                    continue
                confidence = float(roboter.confidence)
                if confidence < self.confidence_schwelle:
                    continue
                roboter_id = int(roboter.robot_id)
                orientierung = (
                    float(roboter.orientation)
                    if roboter.HasField("orientation")
                    else 0.0
                )
                kandidat = (
                    confidence,
                    t_capture,
                    (
                        float(roboter.x),
                        float(roboter.y),
                        orientierung,
                    ),
                )
                self._ersetze_kandidat(
                    daten[feld_name],
                    roboter_id,
                    kandidat,
                )

    def _ersetze_kandidat_einfache_map(self, daten, feld_name, kandidat):
        alt = daten[feld_name]
        if alt is None:
            daten[feld_name] = kandidat
            return
        alt_confidence, alt_zeit, _ = alt
        confidence, zeit, _ = kandidat
        if confidence > alt_confidence or (
            confidence == alt_confidence and zeit > alt_zeit
        ):
            daten[feld_name] = kandidat

    @staticmethod
    def _ersetze_kandidat(ziel, roboter_id, kandidat):
        if roboter_id not in ziel:
            ziel[roboter_id] = kandidat
            return
        alt_confidence, alt_zeit, _ = ziel[roboter_id]
        confidence, zeit, _ = kandidat
        if confidence > alt_confidence or (
            confidence == alt_confidence and zeit > alt_zeit
        ):
            ziel[roboter_id] = kandidat

    def _lese_geometrie(self, paket):
        if not paket.HasField("geometry"):
            return None
        geometrie = paket.geometry
        feld = geometrie.field
        ergebnis = {
            "feld_laenge": float(feld.field_length),
            "feld_breite": float(feld.field_width),
            "tor_breite": float(feld.goal_width),
        }
        if feld.HasField("penalty_area_depth"):
            ergebnis["strafraumtiefe"] = float(feld.penalty_area_depth)
        if feld.HasField("penalty_area_width"):
            ergebnis["strafraumbreite"] = float(feld.penalty_area_width)
        return ergebnis

    def hole_geometrie(self) -> dict | None:
        return None if self._geometrie is None else dict(self._geometrie)

    def fordere_geometrie_neu_an(self):
        self._grosses_paket_eingelesen = False
        self.geometrie_bekannt = False
        self._geometrie = None

    def sende_roboter_befehl(
        self,
        robot_id,
        vx,
        vy,
        v_phi,
        team_gelb=False,
        kick_x=0.0,
        kick_z=0.0,
        spinner=False,
    ):
        self.sende_roboter_befehle(
            [{
                "id": int(robot_id),
                "vx": vx,
                "vy": vy,
                "v_phi": v_phi,
                "kick_x": kick_x,
                "kick_z": kick_z,
                "spinner": spinner,
            }],
            team_gelb=team_gelb,
        )

    def sende_roboter_befehle(self, liste, team_gelb=False):
        packet = grSim_Packet.grSim_Packet()
        packet.commands.timestamp = time.time()
        packet.commands.isteamyellow = bool(team_gelb)

        for befehl in liste:
            robot_cmd = packet.commands.robot_commands.add()
            robot_cmd.id = int(befehl["id"])
            robot_cmd.veltangent = float(befehl["vx"])
            robot_cmd.velnormal = float(befehl["vy"])
            robot_cmd.velangular = float(befehl["v_phi"])
            robot_cmd.kickspeedx = float(befehl.get("kick_x", 0.0))
            robot_cmd.kickspeedz = float(befehl.get("kick_z", 0.0))
            robot_cmd.spinner = bool(befehl.get("spinner", False))
            robot_cmd.wheelsspeed = False

        try:
            self.send_sock.sendto(packet.SerializeToString(), self.grsim_addr)
        except Exception as exc:
            print(f"Fehler beim Senden: {exc}")


class KommunikationRoboter:
    """Wird später für echte Hardware verwendet."""

    def __init__(self):
        pass
