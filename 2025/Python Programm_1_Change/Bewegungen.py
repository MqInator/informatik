import math
from abc import ABC, abstractmethod
from WeltModell import WeltModell
from geometrie import Pose

#Grundaufbau der Bewegungsklasse --> Methoden sind bewegungen ausführen und Bewegung fertig
class BasisBewegung(ABC):
    def __init__(self, welt_modell: WeltModell):
        self.welt_modell = welt_modell

    @abstractmethod
    def ausfuehren_bewegung(self, robot_id: int):
        pass

    @abstractmethod
    def fertig(self, robot_id: int) -> bool:
        pass


# Klasse für eine Bewegung Roboter fährt zu einer gewissen Position und Orierntierung, bis position erreicht ist
#Reglerwerte werden initialisiert + Einschränkungen
class PositionAnfahren(BasisBewegung):
    #Konstruktor 
    def __init__(self, welt_modell: WeltModell):
        super().__init__(welt_modell)
        self.ziel_pose = None #Variable für Zielposition und Orientierung

        # Sehr ruhige Werte für ersten stabilen Test
        self.toleranz_distanz = 80.0   # mm
        self.kp_linear = 0.4
        self.kp_winkel = 1.0

        self.max_v_mms = 400.0         # 400 mm/s = 0.4 m/s
        self.max_v_phi = 1.5           # rad/s

        print("Bewegung: PositionAnfahren sehr stabil bereit!")
    #Methode um Zielposition und Orientierung zu setzen in self.ziel_pose
    def set_ziel(self, x: float, y: float, theta: float):
        self.ziel_pose = Pose(x, y, theta)

    #führt Bewegung aus
    def ausfuehren_bewegung(self, robot_id: int):
        #gibt es keine Zielposition, dann wird abgebrochen und 0 zurückgegeben
        if self.ziel_pose is None: 
            return 0.0, 0.0, 0.0

        #Roboterobjekt wird aus dem Weltmodell geholt
        ich = self.welt_modell.roboter_heim[robot_id]

        #Wenn Roboter nicht aktiv ist, dann wird abgebrochen und 0 zurückgegeben
        if not ich.ist_aktiv:
            return 0.0, 0.0, 0.0

        #aktuellen Positionen und Orientierung wird aus dem Weltmodell geholt
        ist_pos = ich.pose.position
        ist_phi = ich.pose.orientierung

        #differenzbildnung Zielposition- aktuelle Position
        dx = self.ziel_pose.position.x - ist_pos.x
        dy = self.ziel_pose.position.y - ist_pos.y

        #euklidischer Abstand zum Zielpunkt
        abstand = math.hypot(dx, dy)

        # Winkel vom Roboter zum Zielpunkt
        winkel_zum_ziel = math.atan2(dy, dx)

        # Winkelfehler nachrechnen, damit in die effizientere Richtung gedreht wird --> nicht -340 Grad sondern +20 Grad
        winkelfehler_ziel = winkel_zum_ziel - ist_phi
        winkelfehler_ziel = math.atan2(
            math.sin(winkelfehler_ziel),
            math.cos(winkelfehler_ziel)
        )

        # Drehgeschwindigkeit
        v_phi = winkelfehler_ziel * self.kp_winkel  #wert bestimmen über kp-Regler
        v_phi = max(-self.max_v_phi, min(self.max_v_phi, v_phi)) #checken, dass v_phi nicht über max_v_phi/ min hinausgeht

        # Wenn Ziel erreicht ist: stoppen
        if abstand < self.toleranz_distanz:
            return 0.0, 0.0, 0.0

        # Wenn Roboter stark falsch steht: erst drehen, nicht fahren
        if abs(winkelfehler_ziel) > 0.6:
            return 0.0, 0.0, v_phi

        # Vorwärts fahren, sobald er ungefähr richtig ausgerichtet ist
        vx_local = min(self.max_v_mms, abstand * self.kp_linear)

        # Erstmal kein Seitwärtsfahren, dadurch fährt er viel stabiler
        vy_local = 0.0

        return vx_local, vy_local, v_phi    #berechneten Geschwindigkeiten zurückgeben

    #Methode um zu prüfen, ob Zielposition erreicht ist
    def fertig(self, robot_id: int) -> bool:
        #Erhält der Roboter keine Zielposition, dann ist die Bewegung fertig
        if self.ziel_pose is None:  
            return True

        #Position des Roboters wird aus dem Weltmodell geholt
        ich = self.welt_modell.roboter_heim[robot_id]

        #Wenn Roboter nicht aktiv ist, dann ist die Bewegung nicht fertig
        if not ich.ist_aktiv:
            return False

        #bestimmt abstand zwischen aktueller Position und Zielposition
        abstand = ich.pose.position.distanz_zu(self.ziel_pose.position)
        #Wenn abstand kleiner als Toleranz, dann ist Bewegung fertig, sonst nicht --> True/False zurückgeben
        return abstand < self.toleranz_distanz


#Testfunktion zum Anfahren des Balls mit passender Orientierung, Klasse abgeleitet aus Grundaufbau der Bewegungsklasse
class BallAnnehmen(BasisBewegung):

    #Konstruktor von Position anfahren wird übernommen. 
    def __init__(self, welt_modell: WeltModell):
        super().__init__(welt_modell)
        self.anfahren = PositionAnfahren(welt_modell)

    #Methode um Zielposition und Orientierung zu setzen, in diesem Fall die Position des Balls und die Orientierung zum Ball
    def ausfuehren_bewegung(self, robot_id: int):
        #balldaten aus Weltmodell holen, Roboterobjekt aus Weltmodell holen
        ball = self.welt_modell.ball
        roboter = self.welt_modell.roboter_heim[robot_id]
        #wenn beides nicht aktiv abbrechen
        if not ball.ist_aktiv or not roboter.ist_aktiv:
            return 0.0, 0.0, 0.0

        #ball_pos und roboter_pos aus Weltmodell holen
        ball_pos = ball.pose.position
        ich_pos = roboter.pose.position

        #Winkel zum Ball berechnen
        winkel_zum_ball = math.atan2(
            ball_pos.y - ich_pos.y,
            ball_pos.x - ich_pos.x
        )

        #Zielpisition und Orientierung als Ziel setzen
        self.anfahren.set_ziel(
            ball_pos.x,
            ball_pos.y,
            winkel_zum_ball
        )

        #Bewegung ausführen durch ausfuehren der Bewegung mit ausfuehren_bewegung und zurückgeben von True, wenn Bewegung fertig
        return self.anfahren.ausfuehren_bewegung(robot_id)

    def fertig(self, robot_id: int) -> bool:
        return self.anfahren.fertig(robot_id)