import json
import socket
import time

from konfig import GUI_IP, GUI_PORT, GUI_SENDERATE_HZ


class GuiSender:
    """Nicht-blockierender JSON-UDP-Sender fuer die C#-GUI."""

    def __init__(
        self,
        ziel_ip=GUI_IP,
        ziel_port=GUI_PORT,
        senderate_hz=GUI_SENDERATE_HZ,
    ):
        self.ziel = (ziel_ip, int(ziel_port))
        self.mindestabstand_s = 1.0 / max(float(senderate_hz), 0.1)
        self.letztes_senden = -1.0
        self.paketnummer = 0
        self.fehlgeschlagene_sendungen = 0

        self.sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        self.sock.setblocking(False)

    def senden(self, daten):
        """Sendet ein zusammengebautes Paket mit begrenzter Sendefrequenz."""
        jetzt = time.monotonic()
        if jetzt - self.letztes_senden < self.mindestabstand_s:
            return False

        self.paketnummer += 1
        paket = dict(daten)
        paket["paketnummer"] = self.paketnummer
        paket["format"] = "robocup_ssl_debug_v1"

        try:
            payload = json.dumps(
                paket,
                ensure_ascii=False,
                separators=(",", ":"),
            ).encode("utf-8")
            self.sock.sendto(payload, self.ziel)
            self.letztes_senden = jetzt
            return True
        except (OSError, TypeError, ValueError):
            self.fehlgeschlagene_sendungen += 1
            return False

    def schliesse(self):
        try:
            self.sock.close()
        except OSError:
            pass
