import csv
import math
import time

from konfig import DEBUG_LOGDATEI_PFAD


class NullDebugger:
    """Treibt keine Debug-Arbeit; wird im Normalbetrieb statt Debugger verwendet."""

    aktiv = False

    def messe_start(self, *args, **kwargs):
        pass

    def messe_ende(self, *args, **kwargs):
        pass

    def zyklus_ende(self, *args, **kwargs):
        pass

    def setze_daten(self, *args, **kwargs):
        pass

    def warnung(self, *args, **kwargs):
        pass

    def konsolen_ausgabe(self, *args, **kwargs):
        pass

    def log_gepuffert(self, *args, **kwargs):
        pass


class Debugger:
    aktiv = True

    def __init__(
        self,
        schleifenzeit_s,
        logdatei=False,
        logdatei_pfad=DEBUG_LOGDATEI_PFAD,
    ):
        self.schleifenzeit_s = schleifenzeit_s
        self.zeiten = {}
        self.zykluszeiten = []
        self.letzte_statistik = time.monotonic()
        self.letzte_warnung = {}
        self.letzte_konsolen_ausgabe = 0.0
        self.logdatei = logdatei
        self.puffer = []
        self.csv_datei = None
        self.csv_writer = None
        if logdatei:
            self.csv_datei = open(logdatei_pfad, "a", newline="", encoding="utf-8")
            self.csv_writer = csv.writer(self.csv_datei)
            if self.csv_datei.tell() == 0:
                self.csv_writer.writerow([
                    "zeit_s",
                    "ball_roh_x_mm",
                    "ball_roh_y_mm",
                    "ball_filter_x_mm",
                    "ball_filter_y_mm",
                    "befehl_vx_mm_s",
                    "befehl_vy_mm_s",
                    "befehl_vphi_rad_s",
                ])

    def messe_start(self, name):
        self.zeiten[name] = time.perf_counter()

    def messe_ende(self, name):
        start = self.zeiten.pop(name, None)
        if start is None:
            return
        dauer = time.perf_counter() - start
        liste = getattr(self, f"_dauer_{name}", None)
        if liste is None:
            liste = []
            setattr(self, f"_dauer_{name}", liste)
        liste.append(dauer)

    def zyklus_ende(self, zykluszeit_s, anzahl_pakete=0, verworfene=0):
        self.zykluszeiten.append(zykluszeit_s)
        statistik = getattr(self, "_statistik_pakete", [0, 0])
        statistik[0] += anzahl_pakete
        statistik[1] += verworfene

        if time.monotonic() - self.letzte_statistik >= 3.0:
            self._gib_statistik()
            self.letzte_statistik = time.monotonic()

    def warnung(self, art, text):
        jetzt = time.monotonic()
        if jetzt - self.letzte_warnung.get(art, -1.0) >= 1.0:
            print(f"WARNUNG [{art}]: {text}")
            self.letzte_warnung[art] = jetzt

    def setze_daten(self, *args, **kwargs):
        pass

    def konsolen_ausgabe(self, alle_daten, zuletzt):
        jetzt = time.monotonic()
        if jetzt - self.letzte_konsolen_ausgabe < 0.10:
            return
        self.letzte_konsolen_ausgabe = jetzt

        ball = alle_daten.get("ball", {})
        print("\n--- Debug ---")
        print(f"Ball aktiv: {ball.get('ist_aktiv')}")
        gefiltert = ball.get("filtered", {})
        position = gefiltert.get("position", {})
        if position:
            print(
                f"Ball (gefiltert): x={position.get('x', 0):.1f}, "
                f"y={position.get('y', 0):.1f}"
            )
        roh = ball.get("raw", {})
        if roh:
            print(
                "Ball empfangen (SSL-Vision/grSim): "
                f"x={roh.get('x', 0):.1f}, y={roh.get('y', 0):.1f}"
            )
        own = alle_daten.get("eigene_roboter", {})
        for roboter_id, daten in own.items():
            gefiltert = daten.get("filtered", {})
            pose = gefiltert.get("pose", {})
            print(
                f"Roboter {roboter_id}: "
                f"x={pose.get('x', 0):.1f}, y={pose.get('y', 0):.1f}, "
                f"phi={pose.get('phi', 0):.2f}"
            )

    def log_gepuffert(self, daten):
        if not self.logdatei or self.csv_writer is None:
            return
        ball = daten.get("ball", {})
        roh = ball.get("raw", {})
        gefiltert = ball.get("filtered", {})
        position = gefiltert.get("position", {})
        befehl = daten.get("befehle", {}).get("0", {})
        self.puffer.append([
            time.time(),
            roh.get("x", ""),
            roh.get("y", ""),
            position.get("x", ""),
            position.get("y", ""),
            befehl.get("vx", ""),
            befehl.get("vy", ""),
            befehl.get("v_phi", ""),
        ])
        if len(self.puffer) >= 100:
            self.csv_writer.writerows(self.puffer)
            self.puffer.clear()
            self.csv_datei.flush()

    def _gib_statistik(self):
        def mittel_max(name):
            werte = getattr(self, f"_dauer_{name}", [])
            if not werte:
                return 0.0, 0.0
            return sum(werte) / len(werte), max(werte)

        print("\n=== Debug-Zyklusstatistik ===")
        for name in ("empfang", "filter", "regelung", "gui_senden", "gesamt"):
            mittel, maximum = mittel_max(name)
            print(f"{name}: Mittel={mittel*1000:.2f} ms, Max={maximum*1000:.2f} ms")

        if self.zykluszeiten:
            mittel = sum(self.zykluszeiten) / len(self.zykluszeiten)
            maximum = max(self.zykluszeiten)
            print(
                f"Zyklus: Mittel={mittel*1000:.2f} ms, "
                f"Max={maximum*1000:.2f} ms"
            )
        statistik = getattr(self, "_statistik_pakete", [0, 0])
        print(f"Vision-Pakete: {statistik[0]}, verworfen: {statistik[1]}")

        self.zykluszeiten.clear()
        for name in ("empfang", "filter", "regelung", "gui_senden", "gesamt"):
            setattr(self, f"_dauer_{name}", [])
        self._statistik_pakete = [0, 0]

    def pruefe_zustand(self, welt, kommandos, feldmasse=None):
        for obj_name, zustand in list(welt.filter_zustaende().items()):
            for name, wert in zustand.items():
                if isinstance(wert, (int, float)) and not math.isfinite(wert):
                    self.warnung(
                        "nan_inf",
                        f"{obj_name}.{name} ist NaN oder unendlich",
                    )

        for roboter in (
            list(welt.roboter_heim.values())
            + list(welt.roboter_gast.values())
        ):
            if roboter.ist_aktiv:
                x = roboter.pose.position.x
                y = roboter.pose.position.y
                if feldmasse:
                    halb_l = feldmasse["feld_laenge"] / 2.0
                    halb_b = feldmasse["feld_breite"] / 2.0
                    if abs(x) > halb_l or abs(y) > halb_b:
                        self.warnung(
                            "spielfeld",
                            f"Roboter {roboter.roboter_id} außerhalb: "
                            f"x={x:.1f}, y={y:.1f} mm",
                        )

        if welt.ball.ist_aktiv:
            x = welt.ball.pose.position.x
            y = welt.ball.pose.position.y
            if feldmasse:
                halb_l = feldmasse["feld_laenge"] / 2.0
                halb_b = feldmasse["feld_breite"] / 2.0
                if abs(x) > halb_l or abs(y) > halb_b:
                    self.warnung(
                        "spielfeld",
                        f"Ball außerhalb: x={x:.1f}, y={y:.1f} mm",
                    )

        for roboter_id, kommando in kommandos.items():
            if abs(kommando["vx"]) > 500.0 or abs(kommando["vy"]) > 500.0:
                self.warnung(
                    "geschwindigkeitslimit",
                    f"Roboter {roboter_id}: vx/vy über 500 mm/s",
                )
