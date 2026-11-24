# -*- coding: utf-8 -*-
"""Neubau nur an sicheren Stellen (19.10., Punkt 4 der Liste; Daniel 16:53 "jetzt sieht man halt, dass viel zu viel Hopfen
gemacht wird", Vorschlag 16:54 "neue Betriebe nur dort, wo sie ihre Anlaufzeit voraussichtlich ueberleben", 16:57 "ja bau
in der Reihenfolge").

Anlass 1018k: Spieler 2 baute zwischen Tick 19.000 und 25.000 50 Holzfaellerhuetten neu und verlor 47, in denen nie Holz
lag - Nachbau genau dort, wo die Huetten gerade fielen.

GEMESSEN 19.10. 17:33 (Lageprotokolle 1018i/j/k/l, beide Spieler, Holzfaellerhuetten - nur bei ihnen ist "hat geliefert"
messbar, partie_vergleich.MIT_VORRAT): eigene Gebaeude verloren im Umkreis R in den TICKS davor ->
    Umkreis 20:  keine 86 gebaut, 72 % lieferten | 1-2: 205, 33 % | >= 3: 602, 15 %
    Umkreis 10:  keine 162, 57 %                | 1-2: 332, 19 % | >= 3: 399, 17 %
Darum: ein Betrieb (ARTEN) wird nicht gebaut, solange im Umkreis R ein eigenes Gebaeude in den letzten TICKS verloren ging.
Verlust = ein eigenes Gebaeude (ausser Fallgruben und Lagerplaetzen, NICHT_VERLUST) verschwindet aus der Gebaeudeliste.
Pruefung ohne Spiel: src/selfaware/tools/checks/gefahrenzone_pruefen.py."""
from collections import Counter

R, TICKS = 20, 3000
# KORREKTUR 19.10. 17:47 (1018n: Spieler 1 - 121 Apfelplantagen von der Gefahrenzone verhindert, ab ~47.000 keine Nahrung,
# Regelbruch bei 55.409; gemessen war die Zone nur an Holzfaellerhuetten): Nahrung (Apfel 32, Milch 33, Jaeger 7) wird IMMER
# nachgebaut - Regel 50 geht vor
ARTEN = {3, 5, 20, 31}                   # Holzfaeller, Eisenmine, Steinbruch, Hopfen
GRUBE = 67
# eigene, gewollte Abrisse sind keine Verluste: Fallgruben (Kornring-Umbau reisst sie ab, L131) und Lagerplaetze (Lager-
# Umzug in der Eroeffnung reisst das Startlager ab - sonst laege gleich zu Beginn eine Zone am Bergfried)
NICHT_VERLUST = {GRUBE, 10}
# B3 Brandschutz (Daniel 24.11.2026 19:56 "neu platzieren in gebiete die besser geschuetzt bzw. weniger anfaellig fuer feuer", 21:47 "Ja, so
# bauen"). Sandkasten 24.11. (tools/experiments/brand_messen.py): neben einem brennenden Soeldnerposten fingen Wohnhuetten 1 Feld weg nach
# 16-33 Takten Feuer, 3 Felder weg nach 502-940 Takten (auch mit Abriss im ersten Brandtakt); Holzfaellerhuetten 2 und 6 Felder weg nie;
# der Posten brannte ueber 1.500 Takte. Darum: kein Neubau bis BRAND_BAU_R um einen Brand oder Bodenfeuer, solange es brennt, und
# ABSTAND_DAUER Felder Luecke um Gebaeude, die lange brennen (DAUERBRENNER). Beide Startwerte eigene Wahl aus der Messung (6 Felder neben
# einem Soeldnerposten NICHT gemessen) - Regler.
BRAND_BAU_R = 6
DAUERBRENNER = {8}          # Soeldnerposten (BT_MERCENARYPOST): brannte im Sandkasten ueber 1.500 Takte
ABSTAND_DAUER = 6


def schach(a, b):
    return max(abs(a[0] - b[0]), abs(a[1] - b[1]))


def luecke(a, b):
    """Freie Felder zwischen zwei Flaechen (x, y, Kante) - 0 heisst angebaut, negativ ueberlappend."""
    (ax, ay, ab), (bx, by, bb) = a, b
    return max(bx - (ax + ab), ax - (bx + bb), by - (ay + ab), ay - (by + bb))


class Gefahrenzonen:
    def __init__(self, sp, groesse=None):
        self.sp = sp
        self.groesse = groesse      # Funktion(Bauart) -> Kante (Lenker: Bautabelle); ohne: 3
        self.braende = []           # (x, y) brennender Gebaeude und Bodenfeuer-Felder dieser Runde
        self.dauer = []             # (x, y, Kante) eigener Dauerbrenner
        self.vorher = {}            # uid -> (x, y, typ)
        self.verluste = []          # (Tick, (x, y), typ)
        self.verhindert = Counter()
        self.t = 0

    def _kante(self, typ):
        return self.groesse(typ) if self.groesse else 3

    def runde(self, t, G, boden=()):
        if t is None:
            return
        self.braende = [(g["x"] + self._kante(g["typ"]) // 2, g["y"] + self._kante(g["typ"]) // 2) for g in G.values()
                        if (g.get("feuer") or 0) > 0] + [tuple(b) for b in boden]
        self.dauer = [(g["x"], g["y"], self._kante(g["typ"])) for g in G.values()
                      if g.get("besitzer") == self.sp and g["typ"] in DAUERBRENNER]
        jetzt = {g["uid"]: (g["x"], g["y"], g["typ"]) for g in G.values()
                 if g.get("besitzer") == self.sp and g["typ"] not in NICHT_VERLUST and g.get("uid")}
        for uid, (x, y, typ) in self.vorher.items():
            if uid not in jetzt:
                self.verluste.append((t, (x, y), typ))
        self.vorher = jetzt
        self.t = t
        self.verluste = [v for v in self.verluste if t - v[0] <= TICKS]

    def gefaehrdet(self, x, y, t=None):
        t = self.t if t is None else t
        return any(t - tv <= TICKS and schach((x, y), p) <= R for tv, p, _ in self.verluste)

    def brandgrund(self, typ, x, y):
        """Warum hier kein Neubau (B3), oder None."""
        b = self._kante(typ)
        mitte = (x + b // 2, y + b // 2)
        nah = [p for p in self.braende if schach(mitte, p) <= BRAND_BAU_R + b // 2]
        if nah:
            return "Brand/Bodenfeuer bis %d Felder (%d Stellen)" % (BRAND_BAU_R, len(nah))
        flaeche = (x, y, b)
        if typ in DAUERBRENNER:
            return None  # der Platz eines neuen Dauerbrenners selbst ist nicht geregelt (offen) - die Luecke halten die Bauten danach
        if any(luecke(flaeche, d) < ABSTAND_DAUER for d in self.dauer):
            return "weniger als %d Felder Luecke zu einem Dauerbrenner" % ABSTAND_DAUER
        return None

    def erlaubt(self, typ, x, y, t=None):
        if typ in ARTEN and self.gefaehrdet(x, y, t):
            self.verhindert[typ] += 1
            return False
        if self.brandgrund(typ, x, y):
            self.verhindert["brand"] += 1
            return False
        return True

    def rechtecke(self, t=None):
        """Sperrflaechen fuer den Planer (ertragsplaner._orte): je frischer Verlust ein Quadrat mit Rand R."""
        t = self.t if t is None else t
        aus = [(p[0] - R, p[1] - R, p[0] + R, p[1] + R) for tv, p, _ in self.verluste if t - tv <= TICKS]
        # B3: Brandstellen und der Abstand um Dauerbrenner sperren ihren Umkreis fuer jeden Neubau des Planers
        aus += [(p[0] - BRAND_BAU_R, p[1] - BRAND_BAU_R, p[0] + BRAND_BAU_R, p[1] + BRAND_BAU_R) for p in self.braende]
        aus += [(x - ABSTAND_DAUER, y - ABSTAND_DAUER, x + b - 1 + ABSTAND_DAUER, y + b - 1 + ABSTAND_DAUER) for x, y, b in self.dauer]
        return aus

    def bericht(self):
        return "Gefahrenzonen: %d Neubauten verhindert %s" % (sum(self.verhindert.values()), dict(self.verhindert))
