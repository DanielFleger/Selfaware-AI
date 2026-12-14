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

SANDKASTEN 24.11.2026 20:44-20:58 (tools/experiments/lord_befehl_messen.py, data/research/sandkasten_lord_20261124/): beide Befehlswege
bewegen den angegriffenen Lord - 36 von 36 Versuchen (Nahkampf und Beschuss, "ich" 0 und 1, Lord Spieler 1 und 3): er laeuft nach 8-18
Takten los, nach 400 Takten 13-17 Felder naeher am Ziel. URSACHE in Versuch 4: das Fluchtziel lag auf einem Gebaeude - das Spiel lehnt das
ab (setDestinationForUnit: "Befehl angenommen 0"; Gegenprobe Holzfaellerhuette: Mitte und Ecke 0, freies Feld 3 daneben 1). Darum: Ziele
nur auf freien Feldern NEBEN eigenen Gebaeuden (nie auf einer Grundflaeche), begehbar laut Karte, und jede Ablehnung sofort laut melden,
das Ziel sperren und in derselben Runde das naechste nehmen.

Daniel 20:02 "ein lord sollte auf dem keep bleiben": Heimplatz = Mitte des eigenen Bergfrieds, ohne Gefahr geht er dorthin.
WIDERRUFEN 24.11.2026 22:07: die Sandkasten-Messung 21:02 (bergfried_messen.py: oben 0 Verlust gegen 5 Speertraeger, am Boden 31.200) war ein
Messfehler - der per Befehl gesetzte Bergfried hatte keinen funktionierenden Zugang. Daniel 22:07: "der Keep ist aber IMMER erreichbar wenn
man sich den weg dazu macht weil es einen extra eingang vorne hat"; Gegenprobe im Spiel 22:08: wegtest Assassine 27 -> Lord auf dem Bergfried
(262,143) erreichbar (1111). Der Bergfried ist also KEIN gemessener Schutz; die Flucht entscheidet allein die Gefahrenrechnung.
"""

from selfaware.micro.tasks import lordwache as LW

LORD = 55
FERNKAMPF = {22, 23, 70, 72, 74, 76}
TRUPPE = LW.TRUPPE
BERGFRIED = (
    41  # Laufzeit-Bauart BT_STONEKEEP (Bautabelle VillageStudio/lib/gebaeude.json, Bau 61, 7x7)
)
BRAND_R = 3  # L178 (21.10.): eigene Einheiten bis 3 Felder neben einem brennenden Gebaeude verlieren Leben
FLUCHT_WEITE = 30  # eigener Startwert: so weit darf das Fluchtziel hoechstens weg sein (sonst laeuft er durch Feinde)
RUHE_RUNDEN = 5  # eigener Startwert: so viele Runden ohne Gefahr, bevor er zurueckgeht
PRUEF_TAKTE = 150  # eigener Startwert: Kettenpruefung meldete den toten Befehl nach 241 Takten - wir pruefen frueher
BEFEHLSWEGE = ("halten", "laufen")  # Reihenfolge, bis die Sandkasten-Probe den sicheren Weg kennt
# Flucht zur eigenen Armee (Daniel 24.11.2026 22:58 "macht es nicht mehr sinn den lord nicht nur so weit weg wie moeglich aber auch so nah
# wie moeglich an unsere armee zu bringen?", 23:10 "unser lord war orthogonal zu unseren einheiten", 23:11 "ja so bauen"). Versuch 6 Takt
# 128785: der Lord floh nach (301,253)/(325,257), 126 Assassinen standen bei etwa (150,210) - die Rechnung zaehlte "0 eigene", Lord tot 129329.
ARMEE_R = 15  # eigener Startwert: eigene Kaempfer bis so viele Felder um einen Punkt zaehlen zu seiner Gruppe
ARMEE_MIN = 5  # eigener Startwert: ab so vielen Kaempfern ist eine Gruppe eine Armee, zu der der Lord laeuft
WEG_FEIND_R = (
    6  # eigener Startwert: ein Feind bis so viele Felder neben dem Weg sperrt den Weg zur Armee
)
WEG_START = (
    5  # die ersten Felder des Wegs zaehlen nicht - dort stehen die Angreifer, vor denen er flieht
)


def schach(a, b):
    return max(abs(a[0] - b[0]), abs(a[1] - b[1]))


def befehl_fuer(weg, nr, ziel):
    """Der Befehl an das Spiel fuer einen Befehlsweg."""
    if weg == "halten":
        # Wegfuehrung frei: Flucht
        return {"halten": {"nr": [nr], "x": ziel[0], "y": ziel[1]}}
    # laufen mit Vorrang Flucht und durchsetzen: der Kern wiederholt den Laufbefehl, solange die Einheit gegen einen anderen kaempft
    # Wegfuehrung frei: Flucht
    return {
        "angriff": {
            "einheiten": [nr],
            "lauf": [ziel[0], ziel[1]],
            "vorrang": True,
            "durchsetzen": True,
        }
    }


class Lord:
    def __init__(self, sp, begehbar=None, groesse=None):
        self.sp = sp
        self.begehbar = begehbar  # Funktion(punkte) -> Menge begehbarer Punkte (Lenker: pruefe_begehbar), None = ungeprueft
        self.groesse = groesse  # Funktion(Bauart) -> Kantenlaenge (Lenker: Bautabelle NACH_TYP); die Gebaeudeliste fuehrt keine Groesse
        self.gesperrt = set()  # Ziele, die das Spiel abgelehnt hat
        self.nr = None
        self.heim = None
        self.leben_vorher = None
        self.frei = False  # darf der Waechter ihn in dieser Runde mitkaempfen lassen?
        self.flieht = False
        self.ruhe = 0
        self.offen = None  # (Weg-Index, Ziel, Takt, Abstand beim Befehl) des letzten Befehls
        self.weg = 0

    def gefahr(self, L, G, ln, le):
        """[Gruende] der Gefahr und ob er kaempfen darf."""
        lp = (le["x"], le["y"])
        gruende = []
        if self.leben_vorher is not None and le["leben"] < self.leben_vorher:
            gruende.append("verliert Leben %d -> %d" % (self.leben_vorher, le["leben"]))
        angreifer = [
            n
            for n, e in L.items()
            if e.get("besitzer") not in (0, self.sp)
            and e.get("typ") in TRUPPE
            and (e.get("nahziel") == ln or e.get("zieleinheit") == ln)
        ]
        fern = [n for n in angreifer if L[n]["typ"] in FERNKAMPF]
        if fern:
            gruende.append("%d Schuetzen zielen auf ihn" % len(fern))
        brand = [
            n
            for n, g in (G or {}).items()
            if (g.get("feuer") or 0) > 0 and schach((g["x"], g["y"]), lp) <= BRAND_R
        ]
        if brand:
            gruende.append("Brand bis %d Felder (Gebaeude %s)" % (BRAND_R, brand[:3]))
        faellt, text, _feinde, _ = LW.bedrohung(L, self.sp)
        if faellt:
            gruende.append("Rechnung: " + text)
        nur_nahkampf = bool(angreifer) and not fern and not brand and not faellt
        return gruende, nur_nahkampf

    def _flaeche(self, g):
        b = int(g.get("groesse") or (self.groesse(g["typ"]) if self.groesse else 3))
        return g["x"], g["y"], b

    def bergfried(self, G):
        """Mitte unseres Bergfrieds oder None."""
        k = next(
            (
                g
                for g in (G or {}).values()
                if g.get("besitzer") == self.sp and g.get("typ") == BERGFRIED
            ),
            None,
        )
        if k is None:
            return None
        x, y, b = self._flaeche(k)
        return (x + b // 2, y + b // 2)

    def kandidaten(self, G):
        """Freie Felder neben eigenen Gebaeuden (je Seite eins, 2 Felder vor der Grundflaeche) und der Heimplatz - nie auf einer
        Grundflaeche (Sandkasten 24.11.: Ziel auf einem Gebaeude -> 'Befehl angenommen 0')."""
        flaechen = [
            self._flaeche(g)
            for g in (G or {}).values()
            if not (g.get("besitzer") == self.sp and g.get("typ") == BERGFRIED)
        ]  # oben auf dem Bergfried ist ein Ziel

        def frei(p):
            return not any(x <= p[0] < x + b and y <= p[1] < y + b for x, y, b in flaechen)

        aus = []
        for g in (G or {}).values():
            if g.get("besitzer") != self.sp:
                continue
            x, y, b = self._flaeche(g)
            aus += [
                (x - 2, y + b // 2),
                (x + b + 1, y + b // 2),
                (x + b // 2, y - 2),
                (x + b // 2, y + b + 1),
            ]
        aus = [p for p in dict.fromkeys(aus) if frei(p)] + ([self.heim] if self.heim else [])
        aus = [p for p in aus if p not in self.gesperrt]
        if self.begehbar is not None:
            gut = self.begehbar(aus)
            aus = [p for p in aus if p in gut or p == self.heim]
        return aus

    def armee(self, L):
        """(Mitte, Anzahl) der groessten Gruppe eigener Kaempfer (je Kaempfer: wie viele eigene bis ARMEE_R um ihn) oder None."""
        wir = [
            (e["x"], e["y"])
            for e in L.values()
            if e.get("besitzer") == self.sp
            and e.get("typ") in TRUPPE
            and e.get("typ") != LORD
            and e.get("leben", 1) > 0
        ]
        if len(wir) < ARMEE_MIN:
            return None
        best = max(
            wir, key=lambda p: (sum(1 for q in wir if schach(p, q) <= ARMEE_R), -p[0], -p[1])
        )
        gruppe = [q for q in wir if schach(best, q) <= ARMEE_R]
        if len(gruppe) < ARMEE_MIN:
            return None
        return (
            sum(q[0] for q in gruppe) // len(gruppe),
            sum(q[1] for q in gruppe) // len(gruppe),
        ), len(gruppe)

    @staticmethod
    def weg_frei(lp, ziel, feind):
        """Kein Feind bis WEG_FEIND_R neben der geraden Linie lp -> ziel (ab WEG_START Feldern; die Angreifer am Lord zaehlen nicht)."""
        n = max(1, schach(lp, ziel))
        punkte = [
            (lp[0] + (ziel[0] - lp[0]) * i // n, lp[1] + (ziel[1] - lp[1]) * i // n)
            for i in range(WEG_START, n + 1, 2)
        ]
        return not any(schach(p, f) <= WEG_FEIND_R for p in punkte for f in feind)

    def _armee_feld(self, G, mitte):
        """Freies, begehbares Feld an der Mitte der Armee (Mitte, dann Ringe 2 und 4) - nie auf einer Grundflaeche, nie gesperrt."""
        flaechen = [self._flaeche(g) for g in (G or {}).values()]
        ring = [mitte] + [
            (mitte[0] + dx * r, mitte[1] + dy * r)
            for r in (2, 4)
            for dx in (-1, 0, 1)
            for dy in (-1, 0, 1)
            if dx or dy
        ]
        ring = [
            p
            for p in ring
            if p not in self.gesperrt
            and not any(x <= p[0] < x + b and y <= p[1] < y + b for x, y, b in flaechen)
        ]
        if self.begehbar is not None:
            gut = self.begehbar(ring)
            ring = [p for p in ring if p in gut]
        return ring[0] if ring else None

    def fluchtziel(self, L, G, lp):
        """Fluchtziel und Grund. Gibt es eine eigene Armee und fuehrt der Weg zu ihr an keinem Feind vorbei: zur Armee (auch weiter als
        FLUCHT_WEITE). Sonst der sicherste freie Ort bis FLUCHT_WEITE (kein Feuer bis BRAND_R) - mit Armee nur Orte, die nicht weiter von ihr
        weg sind als der Lord, und unter ihnen zuerst die mit den meisten eigenen Kaempfern bis ARMEE_R, dann am weitesten vom Feind."""
        feind = [
            (e["x"], e["y"])
            for e in L.values()
            if e.get("besitzer") not in (0, self.sp) and e.get("typ") in TRUPPE
        ]
        brand = [(g["x"], g["y"]) for g in (G or {}).values() if (g.get("feuer") or 0) > 0]
        armee = self.armee(L)
        if armee and schach(armee[0], lp) > ARMEE_R and self.weg_frei(lp, armee[0], feind):
            feld = self._armee_feld(G, armee[0])
            if feld and all(schach(feld, b) > BRAND_R for b in brand):
                return feld, "zur Armee: %d eigene bei %s" % (armee[1], tuple(armee[0]))
        orte = [
            o
            for o in self.kandidaten(G)
            if schach(o, lp) <= FLUCHT_WEITE and all(schach(o, b) > BRAND_R for b in brand)
        ]
        if armee:
            orte = [o for o in orte if schach(o, armee[0]) <= schach(lp, armee[0])] or orte
        if not orte:
            return None, ""
        if not feind:
            return (self.heim if self.heim in orte else orte[0]), "kein Feind"
        wir = [
            (e["x"], e["y"])
            for e in L.values()
            if e.get("besitzer") == self.sp
            and e.get("typ") in TRUPPE
            and e.get("typ") != LORD
            and e.get("leben", 1) > 0
        ]
        ziel = max(
            orte,
            key=lambda o: (
                sum(1 for q in wir if schach(o, q) <= ARMEE_R),
                min(schach(o, f) for f in feind),
                -schach(o, lp),
            ),
        )
        return ziel, ("Richtung Armee bei %s" % (tuple(armee[0]),) if armee else "keine Armee")

    def _senden(self, befehl, ziel, le, t):
        """True, wenn das Spiel den Befehl nicht abgelehnt hat. Ablehnung ('angenommen 0') sperrt das Ziel."""
        self.offen = (self.weg, ziel, t, schach((le["x"], le["y"]), ziel))
        antwort = befehl(befehl_fuer(BEFEHLSWEGE[self.weg], self.nr, ziel)) or []
        if any("angenommen 0" in str(z) for z in antwort):
            self.gesperrt.add(tuple(ziel))
            self.offen = None
            return False
        return True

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
        return (
            "LORD-BEFEHL WIRKT NICHT: %s nach %s seit %d Takten (Abstand %d -> %d, Laufziel des Spiels %s) - naechster Weg %s"
            % (BEFEHLSWEGE[weg], tuple(ziel), t - t0, d0, d, lauf, BEFEHLSWEGE[self.weg])
        )

    def schritt(self, L, G, t, befehl):
        """Eine Runde. Gibt [Ereignis-Texte]; setzt self.nr und self.frei fuer den Waechter."""
        lord = next(
            (
                (n, e)
                for n, e in L.items()
                if e.get("besitzer") == self.sp and e.get("typ") == LORD and e.get("leben", 1) > 0
            ),
            None,
        )
        if lord is None:
            self.nr, self.frei = None, False
            return []
        self.nr, le = lord
        lp = (le["x"], le["y"])
        self.heim = self.bergfried(G) or self.heim or lp
        aus = []
        alarm = self._pruefen(le, t)
        if alarm:
            aus.append(alarm)
        gruende, nur_nahkampf = self.gefahr(L, G, self.nr, le)
        self.leben_vorher = le["leben"]
        self.frei = nur_nahkampf or not gruende
        if gruende and not nur_nahkampf:
            self.ruhe = 0
            ziel, wohin = self.fluchtziel(L, G, lp)
            for _ in range(3):  # abgelehntes Ziel: sofort das naechste, hoechstens 3 je Runde
                if (
                    not ziel
                    or schach(ziel, lp) <= 2
                    or (self.offen is not None and tuple(self.offen[1]) == tuple(ziel))
                ):
                    break
                if self._senden(befehl, ziel, le, t):
                    self.flieht = True
                    aus.append(
                        "LORD FLIEHT nach %s, %s (%s) - Weg %s, Leben %d"
                        % (
                            tuple(ziel),
                            wohin,
                            "; ".join(gruende),
                            BEFEHLSWEGE[self.weg],
                            le["leben"],
                        )
                    )
                    break
                aus.append(
                    "LORD-ZIEL ABGELEHNT: %s (Befehl angenommen 0) - gesperrt, naechstes Ziel"
                    % (tuple(ziel),)
                )
                ziel, wohin = self.fluchtziel(L, G, lp)
            if not ziel:
                aus.append(
                    "LORD IN GEFAHR, kein sicherer Ort bis %d Felder (%s)"
                    % (FLUCHT_WEITE, "; ".join(gruende))
                )
        elif gruende:
            aus.append(
                "LORD KAEMPFT mit (nur Nahkaempfer, Rechnung laesst ihn leben): %s"
                % "; ".join(gruende)
            )
        elif self.flieht:
            self.ruhe += 1
            if self.ruhe >= RUHE_RUNDEN and schach(self.heim, lp) > 2:
                self._senden(befehl, self.heim, le, t)
                self.flieht = False
                aus.append(
                    "LORD ZURUECK an seinen Platz %s nach %d ruhigen Runden"
                    % (tuple(self.heim), self.ruhe)
                )
        elif self.offen is None and schach(self.heim, lp) > 2:
            # Daniel 20:02 "ein lord sollte auf dem keep bleiben": ohne Gefahr auf den Bergfried (Sandkasten: dort 0 Verlust gegen Nahkampf)
            if self._senden(befehl, self.heim, le, t):
                aus.append(
                    "LORD AUF SEINEN PLATZ %s (%s)"
                    % (tuple(self.heim), "Bergfried" if self.bergfried(G) else "Startplatz")
                )
            else:
                aus.append(
                    "LORD-ZIEL ABGELEHNT: Heimplatz %s (Befehl angenommen 0)" % (tuple(self.heim),)
                )
        return aus
