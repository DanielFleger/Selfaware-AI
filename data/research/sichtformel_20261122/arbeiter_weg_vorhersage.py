# -*- coding: utf-8 -*-
"""Wie gut sagt die gerade Linie vom Ort eines Arbeiters zu seinem Laufziel seinen wirklichen Weg voraus?

Aufruf:  python arbeiter_weg_vorhersage.py <spur.txt> [art ...]   (Vorgabe: 3 6 7 13 21 52 - die Arbeiter mit eigener Reichweite)

Je Lauf (gleiches Laufziel, Einheit geht von Feld zu Feld) die Felder, die der Arbeiter danach wirklich betritt, gegen die gerade Linie
vom Startfeld zum Laufziel: groesster Abstand eines betretenen Feldes zur Linie (Schachabstand zum naechsten Linienfeld). Dazu: kommt er
am Laufziel an (letztes Feld hoechstens 1 vom Laufziel)?"""
import collections
import sys

arten = {a for a in sys.argv[2:] if a.isdigit()} or {"3", "6", "7", "13", "21", "52"}


def linie(a, b):
    (x0, y0), (x1, y1) = a, b
    n = max(abs(x1 - x0), abs(y1 - y0))
    return [(round(x0 + (x1 - x0) * i / n), round(y0 + (y1 - y0) * i / n)) for i in range(n + 1)] if n else [a]


laeufe = collections.defaultdict(list)   # (nr, art, ziel) -> Felder
letzt = {}
for z in open(sys.argv[1], encoding="utf-8", errors="replace"):
    t = z.split()
    if len(t) < 15 or not t[0].isdigit() or t[3] not in arten or t[2] in ("0", "2"):
        continue
    nr, ort, ziel = t[1], (int(t[4]), int(t[5])), (int(t[10]), int(t[11]))
    if ziel == (0, 0):
        continue
    k = (nr, t[3], ziel, letzt.get(nr, (None, 0))[1])
    if letzt.get(nr, (None, 0))[0] != ziel:
        letzt[nr] = (ziel, letzt.get(nr, (None, 0))[1] + 1)
        k = (nr, t[3], ziel, letzt[nr][1])
    if not laeufe[k] or laeufe[k][-1] != ort:
        laeufe[k].append(ort)
# zweite Vorhersage: kuerzester Weg ueber die Weg-Ebene des Spiels (services/wegkarte.weg), wenn eine Feldkarte mitgegeben ist (--karte <datei>)
KARTE = None
if "--karte" in sys.argv:
    import selfaware.services.wegkarte as W
    KARTE = W.lesen(sys.argv[sys.argv.index("--karte") + 1])
abw_weg, n_weg = collections.Counter(), 0
abw, an, n = collections.Counter(), 0, 0
laengen = []
for (nr, art, ziel, _), felder in laeufe.items():
    if len(felder) < 5:
        continue
    n += 1
    li = linie(felder[0], ziel)
    d = max(min(max(abs(f[0] - p[0]), abs(f[1] - p[1])) for p in li) for f in felder)
    abw[min(d, 10)] += 1
    an += max(abs(felder[-1][0] - ziel[0]), abs(felder[-1][1] - ziel[1])) <= 1
    laengen.append(len(felder))
    if KARTE is not None:
        box = (min(felder[0][0], ziel[0]) - 40, min(felder[0][1], ziel[1]) - 40, max(felder[0][0], ziel[0]) + 40, max(felder[0][1], ziel[1]) + 40)
        wg = W.weg(KARTE, felder[0], ziel, box)
        if wg:
            n_weg += 1
            d2 = max(min(max(abs(f[0] - q[0]), abs(f[1] - q[1])) for q in wg) for f in felder)
            abw_weg[min(d2, 10)] += 1
print("Spur %s, Arten %s: %d Laeufe mit mindestens 5 Feldern (mittlere Laenge %d Felder), davon am Laufziel angekommen: %d" % (
    sys.argv[1], sorted(arten, key=int), n, sorted(laengen)[len(laengen) // 2] if laengen else 0, an))
print("groesster Abstand des wirklichen Weges von der geraden Linie (Felder: Laeufe; 10 = 10 und mehr):", sorted(abw.items()))
innen = sum(v for k, v in abw.items() if k <= 2)
print("hoechstens 2 Felder neben der Linie: %d von %d" % (innen, n))
if KARTE is not None:
    print("Weg ueber die Weg-Ebene des Spiels: %d Laeufe mit Weg; groesster Abstand (Felder: Laeufe):" % n_weg, sorted(abw_weg.items()))
    print("hoechstens 2 Felder neben dem gerechneten Weg: %d von %d" % (sum(v for k, v in abw_weg.items() if k <= 2), n_weg))
