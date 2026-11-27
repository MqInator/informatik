# AENDERUNGEN_2

## Kurzfassung
- Der vollständige Programmstand aus `Python Programm_1_Change` wurde nach `Python Programm_2Change` kopiert.
- `2Change` enthält einen nicht-blockierenden JSON-UDP-Sender mit konfigurierbarer 30-Hz-Sendefrequenz.
- Das Debug-Verhalten liegt in `Debug.py`; der Normalbetrieb verwendet einen leeren `NullDebugger`.
- `main.py` unterstützt `--debug`, misst Zyklusphasen und prüft Filter-, Positions-, Limit- und Timeoutzustände.
- Das Avalonia-Projekt wurde für diesen Schritt nicht verändert.
- Die C#-GUI ist bereits SSL-Protobuf-fähig und erwartet auf Port 10006 `SSL_WrapperPacket`.

| Nr. | Datei | Was geändert | Warum | Vorher → Nachher |
|---|---|---|---|---|
| 1 | gesamter Ordner | Inhalt von `Python Programm_1_Change` nach `Python Programm_2Change` kopiert | Unabhängige Weiterentwicklung ohne Änderung von `1Change` | unverändert/isoliert → vollständiger 2Change-Stand |
| 2 | `konfig.py` | Debug-, GUI- und Senderparameter ergänzt | Ein- und Ausschalten ohne Eingriff in die Regelung | keine Schalter → `DEBUG`, `GUI_SENDEN`, `GUI_IP`, `GUI_PORT`, `GUI_SENDERATE_HZ`, Logoption |
| 3 | `GuiKommunikation.py` | Nicht-blockierender JSON-UDP-Sender mit Paketnummer und Senderrate | GUI-Daten sollen getrennt von der Regelungsfrequenz gesendet werden | kein GUI-Sender → begrenzter UDP-Sender |
| 4 | `Debug.py` | `Debugger` und `NullDebugger` mit gemeinsamer Schnittstelle | Kein Debug-Mehraufwand im Normalbetrieb | direkte Debug-Ausgaben → Dummy-Nullobjekt |
| 5 | `main.py` | `--debug`, Timing, Warnungen, GUI-Paket und Debugausgabe eingebunden | Messung und Visualisierung ohne Änderung der P-Regelung | kein CLI- und GUI-Hook → optionales Debugsystem |
| 6 | `WeltModell.py` | Rohmessungen je Objekt und `filter_zustaende()` ergänzt | GUI kann Rohwert und gefilterten Wert vergleichen | nur gefilterte Pose → Roh- und Filterdaten verfügbar |
| 7 | `Kommunikation.py` | Paket- und Verworfenzähler ergänzt | Debug benötigt empfangene/verworfenene Vision-Pakete | keine Zähler → letzte Zyklusanzahl verfügbar |
| 8 | `test_gui_sender.py` | Simulierter Kreisbahn-Sender ohne grSim | Kopplung der GUI unabhängig testen | kein GUI-Test → Kreisbahnsimulation an UDP |
| 9 | `messe_zykluszeit.py` | Einfache Null-/Debug-Benchmarkmessung | Mehraufwand grob quantifizieren | keine Messung → Mittel pro Dummy-Zyklus |
| 10 | `AENDERUNGEN_2.md` | Vollständiges zweites Änderungsprotokoll | Änderungen und GUI-Schnittstelle nachvollziehbar machen | kein 2Change-Protokoll → vollständige Dokumentation |

## GUI-Schnittstelle

### Ergebnis der GUI-Analyse
- Gefundenes Projekt: [Kontrollzentrum.csproj](/C:/Users/Anwender/OneDrive/Desktop/UNI/Github/informatik/Avalonia/Kontrollzentrum/Kontrollzentrum.csproj)
- Die GUI besitzt einen UDP-Empfänger in [UDPListener.cs](/C:/Users/Anwender/OneDrive/Desktop/UNI/Github/informatik/Avalonia/Kontrollzentrum/Services/UDPListener.cs).
- Empfangsport: `10006`.
- Empfang auf allen lokalen Schnittstellen (`IPAddress.Any`).
- Datenformat: SSL-Protobuf `SSL_WrapperPacket` aus `Avalonia/Kontrollzentrum/Protobuf`.
- Der Empfänger lässt `SSL_DetectionFrame` in `ÜbersichtViewModel.UpdatePositions` einlaufen.
- Es gibt kein JSON-, CSV-, Handshake- oder Headerformat in der GUI.
- Die GUI erwartet SSL-Roboterdaten mit Millimeter-Positionen, Radiant-Orientierung, Confidence und optionalen Pixel-/Höhenwerten.
- Die Feldanzeige verwendet 9000 mm × 6000 mm, Zentrum als Ursprung und dreht positive X/Y für die Bildschirmdarstellung nach innen. Positive X/Y werden in `FieldRender.cs` mit `field.Center.X - robot.X * scale` bzw. `field.Center.Y - robot.Y * scale` dargestellt.
- Das bestehende `ÜbersichtViewModel` empfängt gelbe und blaue Roboter, aber keinen Ball, keinen gesendeten Befehl und keine Filtergeschwindigkeiten.
- `FieldRender.cs` rendert die Roboterpositionen mit SSL-x/y-mm-Werten. Die GUI zeigt keine Paketnummer oder Debug-Zykluswerte an.

### Gewählte Schnittstellenentscheidung
Da die GUI bereits einen Empfänger für SSL-Protobuf auf Port `10006` besitzt, bleibt dieser Pfad für bestehende SSL-Roboterdaten kompatibel. Für zusätzliche Filter-, Ball-, Befehl- und Timingdaten ist ein neues einfaches JSON-Datagramm vorgesehen. JSON wurde gewählt, weil die GUI diesen Empfänger noch nicht besitzt und JSON in C# mit Standardmitteln ergänzt werden kann.

Aktuell sendet `GuiKommunikation.py` JSON an `GUI_IP:GUI_PORT`, Standard `127.0.0.1:10006`. Die bestehende GUI kennt JSON noch nicht und verwirft es deshalb vorerst als ungültiges Protobuf. C# wurde absichtlich nicht geändert.

### Beabsichtigtes JSON-Datagramm
Ein Paket enthält genau ein JSON-Objekt pro Zyklus:
- `format`: `"robocup_ssl_debug_v1"`
- `paketnummer`: monotoner Senderpaketzähler
- `timestamp`: Unix-Zeit in Sekunden
- `zykluszeit_s`: Gesamtzykluszeit in Sekunden
- `vision_age_s`: Zeit seit `t_capture` in Sekunden oder `null`
- `paketanzahl`: Anzahl der empfangenen Vision-Rohpakete
- `verworfen_pakete`: Anzahl verworfener Pakete
- `zeiten_s`: empfangene/berechnete Timingwerte
- `ball.raw`: `{x, y}` in mm
- `ball.filtered.position`: `{x, y}` in mm
- `ball.filtered.speed`: `{vx, vy}` in mm/s
- `ball.ist_aktiv`: bool
- `eigene_roboter`: map ID → `{roh, filtered, ist_aktiv}`
- `gegnerische_roboter`: map ID → `{filtered, ist_aktiv}`
- `befehle`: map Robot-ID → `{vx, vy, v_phi}` in mm/s, mm/s, rad/s
- `ziel`: `{x, y, phi}` in mm, mm, rad
- `aktives_verhalten`, `aktive_bewegung`
- `feldgeometrie`: Feldlänge, Feldbreite, Torbreite in mm
- `einheiten`: Kennzeichnung der Einheiten

Empfang und Feldbezug folgen dem SSL-Spielfeldkoordinatensystem: x/y in mm, Ursprung Feldmitte, Winkel in rad gegen den Uhrzeigersinn. Das bestehende `FieldRender` invertiert positive X-/Y-Achsen nur beim Bildschirmzeichnen.

### C#-Ergänzung, die später nötig ist
- Auf Port `10006` zusätzlich JSON erkennen und `JsonSerializer` verwenden.
- Bestehenden SSL-Protobuf-Pfad unverändert behalten.
- Eine Datenklasse für das JSON-Paket ergänzen.
- Das JSON-Event an `ÜbersichtViewModel` weiterreichen.
- Optional Felder für Ball, Filterwerte, Gegner, Befehle, Ziel und Verhalten anzeigen.
- Der bestehende 10006-Protobuf-Empfang darf nicht ersetzt werden.

## Debug-Modus
- Aktivierung dauerhaft über `DEBUG = True` in `konfig.py`.
- Aktivierung nur für einen Lauf über `python main.py --debug`.
- Das Kommandozeilenargument hat Vorrang.
- Standard: kein Debugprint, keine GUI-Verbindung und keine Debugdatenaufbereitung.
- `GUI_SENDEN = True` aktiviert den GUI-Sender unabhängig vom Debug-Modus.
- Mit Debug: GUI-Senden, Timing, Konsolenstatistik alle drei Sekunden, Warnungen und optional CSV.
- `DEBUG_LOGDATEI = True` aktiviert gepuffertes CSV in `gui_debug.csv`.

Warnungen:
- NaN/Inf in Filterzuständen
- Ball oder Roboter außerhalb des Feldes
- gefilterte Positionssprünge über 150 mm
- Befehle über 500 mm/s
- Timeout von Ball oder Roboter
- Zykluszeit über `1.5 × SCHLEIFENZEIT`

Gemessener Mehraufwand wird durch `messe_zykluszeit.py` grob verglichen.

## Änderungen am C#-Projekt
keine

## Geänderte Schnittstellen
| Alt | Neu |
|---|---|
| `run_hauptprogramm()` | `run_hauptprogramm(debug=False)` |
| `main` ohne Argumente | `python main.py [--debug]` |
| `Roboter.update_vision(x, y, phi, t_capture=None)` | unverändert plus neues `roh_position` |
| `Ball.update_vision(x, y, t_capture=None)` | unverändert plus neues `roh_position` |
| neu | `WeltModell.filter_zustaende()` |
| neu | `GuiSender.senden(daten) -> bool` |
| neu | `Debugger` / `NullDebugger` mit identischer Schnittstelle |

## Neue Dateien
- `GuiKommunikation.py`: nicht-blockierender JSON-UDP-Sender.
- `Debug.py`: `Debugger` und `NullDebugger`.
- `test_gui_sender.py`: simulierte Kreisbahndaten für die GUI.
- `messe_zykluszeit.py`: einfacher Debug-/Normal-Benchmark.
- `AENDERUNGEN_2.md`: dieses Protokoll.

## Gelöschte Dinge
- Keine Produktionsklasse, Schnittstelle oder Regelungslogik wurde gelöscht.

## Gewählte Parameter
- `GUI_IP = "127.0.0.1"`
- `GUI_PORT = 10006`, passend zum bestehenden C#-UDP-Empfänger.
- `GUI_SENDERATE_HZ = 30.0 Hz`.
- `DEBUG = False`.
- `GUI_SENDEN = False`.
- Positionssprung-Schwellwert: `150 mm/Zyklus`.
- Geschwindigkeitslimitwarnung: `500 mm/s`.
- Zykluswarnung: `> 1.5 × 0.016 s`.
- CSV-Pufferung: `100` Datensätze vor Schreiben.

## Offene Punkte / Annahmen
- Die GUI verarbeitet derzeit nur SSL-Protobuf. Das neue JSON-Datagramm wird deshalb erst sichtbar, wenn auf C#-Seite ein kleiner Fallback ergänzt wird.
- `10006` wurde gewählt, weil es der bereits gefundene Port des GUI-Projekts ist.
- Die bestehende GUI erhält weiterhin nur die SSL-Roboterdaten; zusätzliche JSON-Felder benötigen C#-UI-Modelle.
- Die Bezeichnung `BallHolen` ist ein aktives Verhalten gemäß diesem Programmpfad. In späteren Strategiemodulen kann der echte Klassenname aus dem Weltmodell/Strategieobjekt übernommen werden.
- Die Rohdaten der Roboter werden aus der letzten kombinierten Kameraauswahl gespeichert.

## Wie teste ich das?
1. Ins Verzeichnis `Python Programm_2Change` wechseln.
2. GUI starten. Aktuell sieht sie bestehende SSL-Roboterpakete auf Port `10006`; die JSON-Dateien werden noch nicht dargestellt.
3. `python test_gui_sender.py` starten. Es sendet zehn Sekunden simulierte Daten an `127.0.0.1:10006`.
4. Optional `python test_gui_sender.py` länger laufen lassen; die Kreisbahn bewegt Ball und Roboter.
5. `python messe_zykluszeit.py` starten und Null-/Debug-Mehraufwand vergleichen.
6. Normalstart: `python main.py`. Es darf keine Debugkonsole und kein GUI-Senden geben, außer `GUI_SENDEN = True`.
7. Debugstart: `python main.py --debug`. Alle drei Sekunden erscheinen Mittelwerte/Maxima; Warnungen erscheinen höchstens einmal pro Sekunde je Typ.
8. Mit grSim: zuerst SSL-Vision auf `224.5.23.2:10020` und Befehle auf `127.0.0.1:20011` prüfen.
9. CSV-Test: `DEBUG_LOGDATEI = True` setzen oder über die Konfiguration aktivieren und `gui_debug.csv` auswerten.
