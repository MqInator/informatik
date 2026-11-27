# AENDERUNGEN

## Kurzfassung
- Die Kalman-Filter verwenden jetzt durchgehend Millimeter, Millimeter/Sekunde und Radiant.
- Die gemessenen Kameradaten werden in `konfig.py` als sigma_pos = 0,5 mm und sigma_phi = 0,12 deg definiert.
- Die Paketverarbeitung liefert ein dataclass-basiertes `VisionDaten`-Objekt ohne Protobuf-Typen außerhalb von `Kommunikation.py`.
- Mehrere Kameras werden nach confidence und Aufnahmezeit zusammengefuehrt.
- Das Weltmodell hat Zeitstempel und eine gemeinsame Timeout-Pruefung.
- Die Filtertest-Simulationen liegen jetzt in eigenen Dateien.

| Nr. | Datei | Was wurde geaendert | Warum | Vorher -> Nachher (kurz) |
|---|---|---|---|---|
| 1 | `KF_Ball.py` | Einheiten auf mm/mm/s umgestellt, benannte Q/R/P-Konstanten, A optional mit dt aufgebaut, Zustand `zustand`, API mit x/y. | Kamera und Filter hatten zuvor verschiedene Einheiten. | measurement-Liste -> initialize(x,y)/update(x,y); x -> zustand |
| 2 | `KF_Roboter.py` | mm/rad-Matrizen, Winkel residual und Zustand normalisiert, API mit x/y/phi, Filterpy/Matplotlib und defekte Zusatzklasse entfernt. | Winkelsprunge und meterbasierte Werte wurden korrigiert. | measurement-Liste -> initialize(x,y,phi)/update(x,y,phi); x -> zustand |
| 3 | `Kommunikation.py` | Neue VisionDaten-Datenklasse, empfangen aller verfuegbaren Pakete, Detection-/Geometry-Parser, confidence-Auswahl, Mehrroboten-Senden. | Kein reproduzierbares Zusammenbauen und Auseinandernehmen von Protobuf-Paketen mehr. | empfange_paket/protobuf -> empfange_pakete/VisionDaten |
| 4 | `main.py` | Vision-Teil auf VisionDaten umgestellt, Timeout-Pruefung eingebunden, MAX_V_MMS korrigiert. | Regelungslogik bleibt unveraendert, aber Vision-Konvertierung wandert aus main.py heraus. | 5000 mm/s -> 500 mm/s; Protobuf -> VisionDaten |
| 5 | `WeltModell.py` | zuletzt_gesehen je Ball/Roboter, Timeout-Pruefung, Neuinitialisierung bei erneuter Sichtung, Vision-Verarbeitung. | Veraltete Objekte durften bisher aktiv bleiben. | ist_aktiv ohne Reset -> gemeinsamer Timeout und Reinitialisierung |
| 6 | `Bewegungen.py` | welt_model konsistent zu welt_modell umbenannt. | Einheitliche interne Benennung. | welt_model -> welt_modell |
| 7 | `Verhalten.py` | Feldmasse und Sicherheitsabstand aus konfig.py, keine inhaltliche Verhaltensaenderung. | Konfiguration zentral nutzbar machen. | Hartcodierte Standardwerte -> konfig.py-Fallback |
| 8 | `geometrie.py` | auskommentierter Duplikatcode am Ende entfernt. | Aufgeraeumter Produktionscode. | Duplikatcode -> nur aktive Implementierung |
| 9 | `konfig.py` | Neue zentrale Konfiguration mit Feldmasse, Sicherheit, Team, ID, IP, Ports, Timeout, confidence und gemessener Kamera-Rauschung. | Einheitliche, leicht aenderbare Parameter. | Werte verteilt -> zentrale benannte Konstanten |
| 10 | `test_kf_ball.py` | Neue Matplotlib-Simulation in mm fuer Ball. | Filtertest aus Produktionsmodul in eigene Testdatei verschoben. | run_test in KF_Ball.py -> eigene Datei |
| 11 | `test_kf_roboter.py` | Neue Matplotlib-Simulation in mm/rad fuer Roboter. | Filtertest aus Produktionsmodul in eigene Testdatei verschoben. | run_robot_test in KF_Roboter.py -> eigene Datei |
| 12 | `Kommunikation.py` | Große/kleine Pakete getrennt, `deque(maxlen=ANZAHL_KAMERAS)` wieder eingebaut, Geometrie intern gecacht und Positionsdaten dataclass-separiert. | Performance-Optimierung bewusst verbessert statt entfernt. | Zusammengesetztes Protobuf -> VisionDaten plus separater Geometrieabruf |
| 13 | `konfig.py` | Neue Konstanten für Geometrieschwelle und Kamerazahl ergänzt. | Paketfilter und deque konfigurierbar halten. | 1000/4 implizit -> benannte Konstanten |
| 14 | `messe_paketgroessen.py` | Neues Messskript fuer Detection-/Geometrie-Paketgroessen angelegt. | Schwelle kann vor Ort aus echten Paketgroessen geprüft werden. | keine Messung -> 10-Sekunden-Statistik |
| 15 | `KF_Ball.py`, `KF_Roboter.py` | Produktive Filter auf `filterpy.KalmanFilter` bzw. `filterpy.ExtendedKalmanFilter` umgestellt; alte Eigenimplementierung als kurzen Formel-Kommentar dokumentiert. | Fuer Performanz wird die optimierte Bibliotheksimplementierung verwendet. | Eigene Matrixberechnung -> filterpy-Prädiktion und -Update |
| 16 | `Kommunikation.py`, `AENDERUNGEN.md` | Fehlende optionale Roboterorientierung mit `0.0` abgesichert und Erneuteinlesung der Geometrie räumt den Cache. | Der Plausibilitätscheck soll auch unvollständige, aber syntaktisch valide Pakete robust verarbeiten. | Orientierung fehlt -> 0 rad; Cache bleibt / wird geleert |

## Geaenderte Schnittstellen

| Alt | Neu |
|---|---|
| `BallKalmanFilter.initialize(measurement)` | `BallKalmanFilter.initialize(x, y)` |
| `BallKalmanFilter.update(measurement)` | `BallKalmanFilter.update(x, y)` |
| `BallKalmanFilter.predict()` | `BallKalmanFilter.predict(dt=None)` |
| `RobotExtendedKalmanFilter.initialize(measurement)` | `RobotExtendedKalmanFilter.initialize(x, y, phi)` |
| `RobotExtendedKalmanFilter.update(measurement)` | `RobotExtendedKalmanFilter.update(x, y, phi)` |
| `RobotExtendedKalmanFilter.predict()` | `RobotExtendedKalmanFilter.predict(dt=None)` |
| `KommunikationGrSim.empfange_paket()` | `KommunikationGrSim.empfange_pakete()` |
| `KommunikationGrSim.sende_roboter_befehl(...)` | unveraendert; zusaetzlich `sende_roboter_befehle(liste, team_gelb=False)` |
| `WeltModell.verarbeite_vision_daten(vision_daten)` | implementiert; akzeptiert jetzt `VisionDaten` |
| `Ball/Roboter.ist_aktiv` | zusaetzlich `zuletzt_gesehen` und `pruefe_timeout(jetzt, timeout)` |
| `KommunikationGrSim.empfange_pakete()` | unveraendert die Name; Rueckgabe jetzt ohne Geometrie: `VisionDaten` oder `None` |
| neu | `KommunikationGrSim.hole_geometrie() -> dict \| None` |
| neu | `KommunikationGrSim.fordere_geometrie_neu_an()` setzt das Geometrie-Flag zurueck |

## Paketverarbeitung
- Schwelle: `GEOMETRIE_PAKET_MIN_BYTES = 1000` Bytes.
- Erkennung: Das erste Protobuf-Feldbyte wird als billige Prüfung verwendet: `0x12` kennzeichnet Geometrie, `0x0A` kennzeichnet Detection. Bei unbekanntem erstem Byte wird ein Paket groesser als die Schwelle vor dem ersten Geometrieempfang als moeglicher Geometriekandidat geparst.
- Sobald Geometrie bekannt ist, werden Pakete mit Geometrie-Tag `0x12` verworfen, ohne sie zu parsen. Das `_grosses_paket_eingelesen`-Flag wird erst nach erfolgreichem Parsen und vorhandenem `geometry`-Feld gesetzt.
- Detection-Pakete werden trotz Überschreiten der Schwelle niemals verworfen: Der Detection-Tag `0x0A` speichert das rohe Paket immer in der `deque(maxlen=ANZAHL_KAMERAS)`.
- `ANZAHL_KAMERAS = 4`. Nur die letzten vier rohen Detection-Pakete werden nach dem Leeren des Sockets geparst. Danach wird die deque geleert, damit alte Daten keinen zweiten Filter-Update ausloesen.

## Neue Dateien
- `konfig.py`: zentrale Standardwerte und gemessene Kameraparameter.
- `test_kf_ball.py`: Matplotlib-Simulation des Ball-Kalman-Filters.
- `test_kf_roboter.py`: Matplotlib-Simulation des Roboter-EKF.
- `AENDERUNGEN.md`: dieses Änderungsprotokoll.

## Geloeschte Dinge
- `OmniRobotFilterPy` und die dazugehörige filterpy-Simulation in `KF_Roboter.py`.
- `matplotlib` aus den Modulköpfen der Produktionsfilter. `filterpy` wurde später bewusst für die produktive Filterimplementierung hinzugefügt.
- Der auskommentierte Duplikatcode am Ende von `geometrie.py`.
- Die Logik fuer Roboter ohne ID aus der Vision-Verarbeitung.
- Die bewusste Größenheuristik, `_grosses_paket_eingelesen` und `deque(maxlen=4)` wurden nicht geloescht, sondern mit Tag-Pruefung abgesichert.

## Gewaehlte Parameter
- Produktive Bibliothek: `filterpy` für den linearen Ball-KF und den nichtlinearen Roboter-EKF.
- Kamera: `KAMERA_SIGMA_POS_MM = 0.5` mm, daher `R_pos = 0.25` mm².
- Kamera-Winkel: `KAMERA_SIGMA_PHI_GRAD = 0.12` Grad = 0.002094395 rad, daher `R_phi = 0.000004386` rad².
- Ball-Q: Position `0.04 mm²`, Geschwindigkeit `4.0 mm²/s²`. Die kleinen Positionswerte passen zum sehr ruhigen Kameraempfang; das kleine Geschwindigkeits-Q verhindert sprungartiges Speed-Tracking.
- Ball-P: Position `1.0 mm²`, Geschwindigkeit `400.0 mm²/s²`. Die Position beginnt recht sicher, die Geschwindigkeit bleibt fuer saubere Einschaetzung unsicher.
- Roboter-Q: Position `0.04 mm²`, psi `0.000004 rad²`, theta `0.0001 rad²`, Speed `4.0 mm²/s²`.
- Roboter-R: Position `0.25 mm²`; Winkel `0.000004386 rad²`.
- Roboter-P: Position `1.0 mm²`, psi `R_phi`, theta `0.01 rad²`, Speed `400.0 mm²/s²`.
- Vision-Timeout: `0.2 s`.
- Confidence-Schwellwert: `0.5`.
- Geometrieschwelle: `GEOMETRIE_PAKET_MIN_BYTES = 1000`.
- Anzahl Kamerapakete pro Schleifendurchlauf: `ANZAHL_KAMERAS = 4`.
- Maximale Regelgeschwindigkeit in `main.py`: `500 mm/s`.

## Offene Punkte / Annahmen
- Die Feldgeometrie wird aus dem Geometrie-Paket gelesen, sobald eines im aktuellen Empfangsdurchlauf ankommt. Verhalten.py verwendet weiterhin die Standardwerte aus konfig.py als Fallback.
- Bei mehreren Messungen entscheidet die Kombination aus höchster confidence und neuerem t_capture.
- Die Zuordnung Yellow -> heim und Blue -> gast entspricht dem bisherigen Weltmodell; main.py wählt die passende eigene Teamgruppe.
- `steuerung.py`, `test_sender.py` und `test_receiver.py` wurden wegen der ausdruecklichen Vorgabe nicht angefasst. Vorhandene sys.path-Zeilen bleiben dort deshalb stehen.

## Wie teste ich das?
1. Abhaengigkeiten pruefen: `python -m pip install numpy protobuf filterpy matplotlib`.
2. Im Ordner ausfuehren: `python test_kf_ball.py`. Es sollten Ballwahrheit, verrauschte Messungen und KF-Spur mit Millimeter-Achsen erscheinen.
3. Ausfuehren: `python test_kf_roboter.py`. Es sollte ein diagonal fahrender Roboter in einem mm-Feld mit Kamera- und EKF-Spur sichtbar sein.
4. Mit grSim starten: Vision-Multicast `224.5.23.2:10020`, Befehlsziel `127.0.0.1:20011` oder die Werte in konfig.py anpassen.
5. `python main.py` starten. Ball und eigener Roboter sollten nach Empfang gefiltert werden; bei fehlendem Bild werden beide nach dem Timeout inaktiv.
6. Einen Roboter bewegen oder kurz ausblenden und beobachten, ob sich die Pose glatt bewegt und nach 0,2 Sekunden als inaktiv gilt.
7. `python messe_paketgroessen.py` starten. Die Ausgabe zeigt Min/Max/Mittel fuer Detection-, Geometrie- und unbekannte Pakete. Vergleiche besonders den kleinsten Geometriewert und den größten Detectionwert mit `GEOMETRIE_PAKET_MIN_BYTES = 1000`.
8. In grSim 16 gelbe und 16 blaue Roboter einsetzen oder zumindest mehrere IDs gleichzeitig bewegen. Alle confidente Positionen sollen weiterhin in `roboter_gelb` bzw. `roboter_blau` ankommen; pro Objekt darf im Schleifendurchlauf nur eine beste Messung verarbeitet werden.
