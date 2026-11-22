# -*- coding: utf-8 -*-
"""Lauftempo je Hoehenunterschied aus der Takt-Spur (samurai_spur.log) und der Feldkarte des Spiels (wegkarte: Hoehe je Feld).

Aufruf:  python hangtempo_aus_spur.py <wegkarte.txt> <spur-Ausschnitt.txt> [<spur-Ausschnitt.txt> ...] [--art 73] [--roh]

Ein Schritt = zwei aufeinanderfolgende Spur-Zeilen derselben Einheit mit Schachabstand 1, beide im selben Laufzustand, und der Schritt
davor endete genau am Anfang dieses Schrittes (die Einheit lief durch - der erste Schritt nach dem Stehen zaehlt nicht, seine Dauer
enthaelt die Wartezeit). Anders als tempo_aus_spur.py gibt es KEINE Obergrenze von 40 Takten - die hat langsame Schritte am Hang
weggelassen. Ausgabe je Art: Schritte nach Hoehenunterschied (Zielfeld minus Startfeld), gerade und schraeg getrennt.
"""
import collections
import re
import statistics
import sys


def karte_lesen(pfad):
    zeilen = open(pfad, encoding="utf-8").read().splitlines()
    kopf = {k: int(v) for k, v in re.findall(r"(\w+)=(\d+)", zeilen[0])}
    h = {}
    for j, z in enumerate(zeilen[1:]):
        for i, t in enumerate(z.split()):
            h[(kopf["x0"] + i, kopf["y0"] + j)] = int(t.split(":")[4])
    return h


def schritte_lesen(pfad, hoehe):
    """[(art, besitzer, nr, takt, dauer, von, nach, dh, schraeg)]"""
    letzt = {}   # nr -> (takt, x, y, zustand, lief_durch)
    aus = []
    for z in open(pfad, encoding="utf-8", errors="replace"):
        t = z.split()
        if len(t) < 15 or not t[0].isdigit():
            if z.startswith("spur epoche"):
                letzt.clear()
            continue
        try:
            takt, nr, bes, art, x, y, zustand = (int(v) for v in t[:7])
        except ValueError:
            continue
        v = letzt.get(nr)
        if v is None or (v[1], v[2]) == (x, y):
            if v is None:
                letzt[nr] = (takt, x, y, zustand, False)
            else:
                # gleiche Stelle: Zustand merken; ein Zustandswechsel unterbricht das Durchlaufen
                letzt[nr] = (v[0], x, y, zustand, v[4] and zustand == v[3])
            continue
        d = max(abs(x - v[1]), abs(y - v[2]))
        if d == 1 and v[4] and zustand == v[3]:
            von, nach = (v[1], v[2]), (x, y)
            if von in hoehe and nach in hoehe:
                aus.append((art, bes, nr, takt, takt - v[0], von, nach, hoehe[nach] - hoehe[von], abs(x - v[1]) + abs(y - v[2]) == 2))
        letzt[nr] = (takt, x, y, zustand, d == 1)
    return aus


def klasse(dh):
    if dh == 0:
        return "eben (0)"
    for g in (2, 5, 10, 20, 255):
        if abs(dh) <= g:
            return ("bergauf +%s" if dh > 0 else "bergab -%s") % ("%d bis %d" % ({2: 1, 5: 3, 10: 6, 20: 11, 255: 21}[g], g))


if __name__ == "__main__":
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    art_nur = int(sys.argv[sys.argv.index("--art") + 1]) if "--art" in sys.argv else None
    if art_nur is not None:
        args = [a for a in args if a != str(art_nur)]
    hoehe = karte_lesen(args[0])
    alle = []
    for p in args[1:]:
        alle += schritte_lesen(p, hoehe)
    je = collections.defaultdict(lambda: collections.defaultdict(list))
    for art, bes, nr, takt, dauer, von, nach, dh, schraeg in alle:
        if art_nur is None or art == art_nur:
            je[art][(klasse(dh), schraeg)].append(dauer)
    print("Karte %s, Spuren %s: %d Schritte" % (args[0], args[1:], len(alle)))
    for art in sorted(je):
        n = sum(len(v) for v in je[art].values())
        if n < 30:
            continue
        print("Art %d (%d Schritte) - Takte je Schritt: Anzahl, kleinster / mittlerer (Median) / groesster" % (art, n))
        for (k, schraeg), v in sorted(je[art].items(), key=lambda kv: (kv[0][0], kv[0][1])):
            v.sort()
            print("   %-22s %-7s %5d   %3d / %5.1f / %3d" % (k, "schraeg" if schraeg else "gerade", len(v), v[0], statistics.median(v), v[-1]))
    if "--roh" in sys.argv:
        for s in alle:
            if art_nur is None or s[0] == art_nur:
                print("roh", *s)
