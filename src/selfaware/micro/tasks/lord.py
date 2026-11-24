# -*- coding: utf-8 -*-
"""Lord-Steuerung: der EINZIGE Befehlsgeber fuer unseren Lord (Plan L1, Blatt SAI_2026-11-24_plan-lord-brandschutz.html; Daniel 24.11.2026
20:02 "ein lord sollte auf dem keep bleiben aber kann auch fuer verteidigung eingesetzt werden, der lord sollte moeglichst schlau von einer
gefahr weglaufen", 20:09 "Das sollte ja nicht an einer gewissen einheitenart liegen", 20:14 "Ja, so bauen").

Anlass, gemessen in Versuch 4 (24.11.): der Lord stand ueber 18.000 Takte auf (232,276), wurde beschossen, stand zuletzt im Feuer (Leben
57.000 -> 23.275); die alte Lord-Wache lief nie (hing an streitkolben), der Waechter liess ihn erst bei 35 % Leben fliehen, und den einen
Fluchtbefehl (halten, Takt 32.957) fuehrte das Spiel nicht aus (Kettenpruefung: NOT SEEN nach 241 Takten). Lord tot bei Takt 38.051.

Je Runde:
1. Gefahr frueh: Leben verloren, ein Schuetze zielt auf ihn, ein Gebaeude bis BRAND_R Felder brennt, oder die Gefechtsrechnung der
   Lord-Wache (lordwache.bedrohung) laesst ihn gegen den Anmarsch fallen.
2. Nur Nahkaempfer greifen an und die Rechnung laesst ihn leben -> er darf kaempfen (frei = True; dann fuehrt ihn der Waechter mit).
3. Sonst bei Gefahr Flucht zum sichersten eigenen Ort bis FLUCHT_WEITE Felder (am weitesten von jeder feindlichen Truppe, nicht am Feuer);
   nach RUHE_RUNDEN ohne Gefahr zurueck an seinen Heimplatz (wo er zu Beginn stand: am Bergfried - aus dem Spiel, keine feste Koordinate).
4. Jeder Befehl wird geprueft: laeuft der Lord nach PRUEF_TAKTEN nicht auf sein Ziel zu, Alarmzeile LORD-BEFEHL WIRKT NICHT und der
   naechste Befehlsweg aus BEFEHLSWEGE. Welcher Weg den kaempfenden Lord sicher bewegt, misst die Sandkasten-Probe (Plan L2/L3).
Startwerte BRAND_R (L178: IM FEUER bis 3 Felder), sonst eigene Startwerte, als solche gekennzeichnet; Pruefung ohne Spiel: tests/test_lord.py.
"""

from selfaware.micro.tasks import lordwache as LW

LORD = 55
FERNKAMPF = {22, 23, 70, 72, 74, 76}
TRUPPE = LW.TRUPPE
BRAND_R = 3                # L178 (21.10.): eigene Einheiten bis 3 Felder neben einem brennenden Gebaeude verlieren Leben
FLUCHT_WEITE = 30          # eigener Startwert: so weit darf das Fluchtziel hoechstens weg sein (sonst laeuft er durch Feinde)
RUHE_RUNDEN = 5            # eigener Startwert: so viele Runden ohne Gefahr, bevor er zurueckgeht
PRUEF_TAKTE = 150          # eigener Startwert: Kettenpruefung meldete den toten Befehl nach 241 Takten - wir pruefen frueher
BEFEHLSWEGE = ("halten", "laufen")   # Reihenfolge, bis die Sandkasten-Probe den sicheren Weg kennt


def schach(a, b):
    return max(abs(a[0] - b[0]), abs(a[1] - b[1]))


def befehl_fuer(weg, nr, ziel):
    """Der Befehl an das Spiel fuer einen Befehlsweg."""
    if weg == "halten":
        # Wegfuehrung frei: Flucht
        return {"halten": {"nr": [nr], "x": ziel[0], "y": ziel[1]}}
    # laufen mit Vorrang Flucht und durchsetzen: der Kern wiederholt den Laufbefehl, solange die Einheit gegen einen anderen kaempft
    # Wegfuehrung frei: Flucht
    return {"angriff": {"einheiten": [nr], "lauf": [ziel[0], ziel[1]], "vorrang": True, "durchsetzen": True}}


class Lord:
    def __init__(self, sp):
        self.sp = sp
        self.nr = None
        self.heim = None
        self.leben_vorher = None
        self.frei = False            # darf der Waechter ihn in dieser Runde mitkaempfen lassen?
        self.flieht = False
        self.ruhe = 0
        self.offen = None            # (Weg-Index, Ziel, Takt, Abstand beim Befehl) des letzten Befehls
        self.weg = 0

    def gefahr(self, L, G, ln, le):
        """[Gruende] der Gefahr und ob er kaempfen darf."""
        lp = (le["x"], le["y"])
        gruende = []
        if self.leben_vorher is not None and le["leben"] < self.leben_vorher:
            gruende.append("verliert Leben %d -> %d" % (self.leben_vorher, le["leben"]))
        angreifer = [n for n, e in L.items() if e.get("besitzer") not in (0, self.sp) and e.get("typ") in TRUPPE
                     and (e.get("nahziel") == ln or e.get("zieleinheit") == ln)]
        fern = [n for n in angreifer if L[n]["typ"] in FERNKAMPF]
        if fern:
            gruende.append("%d Schuetzen zielen auf ihn" % len(fern))
        brand = [n for n, g in (G or {}).items() if (g.get("feuer") or 0) > 0 and schach((g["x"], g["y"]), lp) <= BRAND_R]
        if brand:
            gruende.append("Brand bis %d Felder (Gebaeude %s)" % (BRAND_R, brand[:3]))
        faellt, text, _feinde, _ = LW.bedrohung(L, self.sp)
        if faellt:
            gruende.append("Rechnung: " + text)
        nur_nahkampf = bool(angreifer) and not fern and not brand and not faellt
        return gruende, nur_nahkampf

    def fluchtziel(self, L, G, lp):
        """Sicherster eigener Ort bis FLUCHT_WEITE: am weitesten von jeder feindlichen Truppe, kein Feuer bis BRAND_R."""
        feind = [(e["x"], e["y"]) for e in L.values() if e.get("besitzer") not in (0, self.sp) and e.get("typ") in TRUPPE]
        brand = [(g["x"], g["y"]) for g in (G or {}).values() if (g.get("feuer") or 0) > 0]
        orte = [(g["x"], g["y"]) for g in (G or {}).values() if g.get("besitzer") == self.sp] + ([self.heim] if self.heim else [])
        orte = [o for o in orte if schach(o, lp) <= FLUCHT_WEITE and all(schach(o, b) > BRAND_R for b in brand)]
        if not orte:
            return None
        if not feind:
            return self.heim
        return max(orte, key=lambda o: (min(schach(o, f) for f in feind), -schach(o, lp)))

    def _senden(self, befehl, ziel, le, t):
        self.offen = (self.weg, ziel, t, schach((le["x"], le["y"]), ziel))
        befehl(befehl_fuer(BEFEHLSWEGE[self.weg], self.nr, ziel))

    def _pruefen(self, le, t):
        """Wirkt der letzte Befehl? Sonst Alarm und naechster Befehlsweg (None, wenn alles gut oder noch zu frueh)."""
        if self.offen is None:
            return None
        weg, ziel, t0, d0 = self.offen
        d = schach((le["x"], le["y"]), ziel)
        lauf = (le.get("laufx"), le.get("laufy"))
        if d <= 2 or lauf == tuple(ziel) or d < d0:
            if d <= 2:
                self.offen = None
            return None
        if t - t0 < PRUEF_TAKTE:
            return None
        self.weg = (weg + 1) % len(BEFEHLSWEGE)
        self.offen = None
        return "LORD-BEFEHL WIRKT NICHT: %s nach %s seit %d Takten (Abstand %d -> %d, Laufziel des Spiels %s) - naechster Weg %s" % (
            BEFEHLSWEGE[weg], tuple(ziel), t - t0, d0, d, lauf, BEFEHLSWEGE[self.weg])

    def schritt(self, L, G, t, befehl):
        """Eine Runde. Gibt [Ereignis-Texte]; setzt self.nr und self.frei fuer den Waechter."""
        lord = next(((n, e) for n, e in L.items() if e.get("besitzer") == self.sp and e.get("typ") == LORD and e.get("leben", 1) > 0), None)
        if lord is None:
            self.nr, self.frei = None, False
            return []
        self.nr, le = lord
        lp = (le["x"], le["y"])
        if self.heim is None:
            self.heim = lp
        aus = []
        alarm = self._pruefen(le, t)
        if alarm:
            aus.append(alarm)
        gruende, nur_nahkampf = self.gefahr(L, G, self.nr, le)
        self.leben_vorher = le["leben"]
        self.frei = nur_nahkampf or not gruende
        if gruende and not nur_nahkampf:
            self.ruhe = 0
            ziel = self.fluchtziel(L, G, lp)
            if ziel and schach(ziel, lp) > 2 and (self.offen is None or tuple(self.offen[1]) != tuple(ziel)):
                self._senden(befehl, ziel, le, t)
                self.flieht = True
                aus.append("LORD FLIEHT nach %s (%s) - Weg %s, Leben %d" % (tuple(ziel), "; ".join(gruende), BEFEHLSWEGE[self.weg], le["leben"]))
            elif not ziel:
                aus.append("LORD IN GEFAHR, kein sicherer Ort bis %d Felder (%s)" % (FLUCHT_WEITE, "; ".join(gruende)))
        elif gruende:
            aus.append("LORD KAEMPFT mit (nur Nahkaempfer, Rechnung laesst ihn leben): %s" % "; ".join(gruende))
        elif self.flieht:
            self.ruhe += 1
            if self.ruhe >= RUHE_RUNDEN and schach(self.heim, lp) > 2:
                self._senden(befehl, self.heim, le, t)
                self.flieht = False
                aus.append("LORD ZURUECK an seinen Platz %s nach %d ruhigen Runden" % (tuple(self.heim), self.ruhe))
        return aus
