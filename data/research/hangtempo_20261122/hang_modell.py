# -*- coding: utf-8 -*-
"""Nachbau der Spielregel fuers Lauftempo am Hang und Vergleich mit gemessenen Schritten.

Quelle der Regel: Export reference/functions/0052f7e0.json (calculateUnitMovementSpeed) und 00579300.json (updateUnits):
- ein Bewegungsschritt, sobald mehr als (berechnetes Tempo + Zustands-Tempo + Verzoegerung) Takte seit dem letzten vergangen sind;
  auf ebenem Boden ist das berechnete Tempo der Grundwert der Art (DAT_UNIT_MOVEMENT_SPEED_ARRAY, aus der Spieldatei gelesen:
  Assassine 73 = 1, Speertraeger 24 = 1, Bogenschuetze 22 = 1, Holzfaeller 3 = 2). 8 Bewegungsschritte je Feld (Ort in Achtelfeldern).
- alle 8 AUFRUFE (einer je Bewegungsschritt, also einmal je Feld; in Gebaeuden alle 4) gleicht das Spiel die Hoehe der Einheit an die
  ihres Feldes an. Erste Fassung dieses Modells rechnete "alle 8 Takte" und lag um den Faktor 4 zu niedrig (Assassine 201). Rueckstand r = Feldhoehe - Hoehe der Einheit:
  r >= 17: Hoehe springt, kein Zuschlag; 12-16: Zuschlag 5, Hoehe +4; 8-11: 4, +4; 4-7: 3, +3; 2-3: 1, +2; 1: 0, +1.
  Bergab kein Zuschlag, die Hoehe sinkt um 1 bis 4 (ab 17 Sprung).

Das Modell rechnet je Feld: Rueckstand = Feldhoehe - Hoehe der Einheit, Takte = Takte auf ebenem Boden + 8 x Zuschlag, die Hoehe der
Einheit rueckt um die Stufe nach. NICHT nachgebaut: bei welchem Schritt die Anpassung einer Einheit faellt (haengt an ihrer Nummer -
das einzelne Feld ist gegen die Messung um bis zu ein Feld verschoben), Zuschlaege fuer Gelaende-Bits, Trupp-Tempo, Zustands-Tempo.

Aufruf:  python hang_modell.py <wegkarte.txt> <spur.txt> <nr> [takte_eben=16] [spur2.txt ...]
Gibt je Schritt der Einheit nr aus: Feld, Hoehe, gemessene Takte, Modell-Takte.
"""
import sys

from hangtempo_aus_spur import karte_lesen

SCHRITTE_JE_FELD = 8  # Ort in Achtelfeldern


def zuschlag(r):
    """(Zuschlag aufs Tempo, Aenderung der Einheitenhoehe) fuer den Rueckstand r (Feldhoehe - Einheitenhoehe)."""
    if r > 0:
        if r >= 17:
            return 0, r
        if r >= 12:
            return 5, 4
        if r >= 8:
            return 4, 4
        if r >= 4:
            return 3, 3
        if r >= 2:
            return 1, 2
        return 0, 1
    if r < 0:
        a = -r
        if a > 16:
            return 0, r
        if a >= 12:
            return 0, -4
        if a >= 8:
            return 0, -3
        if a >= 4:
            return 0, -2
        return 0, -1
    return 0, 0


def feld_takte(takte_eben, hoehe_einheit, hoehe_feld):
    """Takte fuer die 8 Bewegungsschritte nach einer Anpassung auf einem Feld der Hoehe hoehe_feld.
    Gibt (Takte, neue Hoehe der Einheit) zurueck. takte_eben: gemessene Takte je Feld auf ebenem Boden (8 x Periode)."""
    z, dh = zuschlag(hoehe_feld - hoehe_einheit)
    return takte_eben + SCHRITTE_JE_FELD * z, hoehe_einheit + dh


def weg_takte(takte_eben, hoehen):
    """Takte je Feld fuer eine Folge von Feldhoehen (das erste Feld ist der Start, die Einheit steht dort auf dessen Hoehe).
    Die Anpassung faellt im Spiel nicht auf die Feldgrenze - die Summe ueber den Weg stimmt, das einzelne Feld ist verschoben."""
    u, aus = hoehen[0], []
    for h in hoehen[1:]:
        t, u = feld_takte(takte_eben, u, h)
        aus.append(t)
    return aus


if __name__ == "__main__":
    karte = karte_lesen(sys.argv[1])
    nr = int(sys.argv[3])
    grund = float(sys.argv[4]) if len(sys.argv) > 4 else 16.0
    for spur in [sys.argv[2]] + sys.argv[5:]:
        zeilen = []
        for z in open(spur, encoding="utf-8", errors="replace"):
            t = z.split()
            if len(t) >= 15 and t[0].isdigit() and t[1] == str(nr):
                zeilen.append((int(t[0]), int(t[4]), int(t[5]), int(t[6])))
        # nur Ortswechsel
        orte = [zeilen[0]] if zeilen else []
        for e in zeilen[1:]:
            if (e[1], e[2]) != (orte[-1][1], orte[-1][2]):
                orte.append(e)
        print("Spur %s, Einheit %d: %d Ortswechsel" % (spur, nr, len(orte) - 1))
        hoehen = [karte[(x, y)] for _, x, y, _ in orte]
        modell = weg_takte(grund, hoehen)
        for i in range(1, len(orte)):
            gemessen = orte[i][0] - orte[i - 1][0]
            if hoehen[i] != hoehen[i - 1] or abs(gemessen - modell[i - 1]) > 4 or i > len(orte) - 3:
                print("  Takt %5d  (%3d,%3d) Hoehe %3d -> (%3d,%3d) Hoehe %3d   gemessen %3d   Modell %5.1f" % (
                    orte[i][0], orte[i - 1][1], orte[i - 1][2], hoehen[i - 1], orte[i][1], orte[i][2], hoehen[i], gemessen, modell[i - 1]))
