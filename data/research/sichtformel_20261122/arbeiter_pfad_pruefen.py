# -*- coding: utf-8 -*-
"""Trifft der aus dem Spiel gelesene Wegplan eines Arbeiters (samurai_pfad.log, Kern 148) seinen wirklichen Weg (samurai_spur.log)?

Aufruf:  python arbeiter_pfad_pruefen.py <pfad-Ausschnitt.txt> <spur-Ausschnitt.txt>

Je Zeile des Pfad-Protokolls ("takt nr art besitzer anzahl x y x y ..."): die Felder, die die Einheit danach laut Spur wirklich betritt,
bis zu ihrer naechsten Pfad-Zeile. Gezaehlt: Plaene mit mindestens 5 wirklich betretenen Feldern; groesster Abstand eines betretenen
Feldes zum naechsten Planfeld (0 = jedes betretene Feld liegt auf dem Plan)."""
import bisect
import collections
import sys

plaene = collections.defaultdict(list)
for z in open(sys.argv[1], encoding="utf-8", errors="replace"):
    t = z.split()
    if len(t) < 7 or not t[0].isdigit():
        continue
    n = int(t[4])
    plaene[t[1]].append((int(t[0]), {(int(t[5 + 2 * i]), int(t[6 + 2 * i])) for i in range(n) if 6 + 2 * i < len(t)}))
orte = collections.defaultdict(list)
for z in open(sys.argv[2], encoding="utf-8", errors="replace"):
    t = z.split()
    if len(t) >= 15 and t[0].isdigit() and t[1] in plaene and t[4].lstrip("-").isdigit():
        o = (int(t[4]), int(t[5]))
        if not orte[t[1]] or orte[t[1]][-1][1] != o:
            orte[t[1]].append((int(t[0]), o))
abw, n = collections.Counter(), 0
for nr, pl in plaene.items():
    takte = [x[0] for x in orte[nr]]
    for i, (t0, felder) in enumerate(pl):
        t1 = pl[i + 1][0] if i + 1 < len(pl) else 10 ** 9
        betreten = [o for t, o in orte[nr][bisect.bisect_right(takte, t0):] if t < t1]
        if len(betreten) < 5 or not felder:
            continue
        n += 1
        d = max(min(max(abs(o[0] - f[0]), abs(o[1] - f[1])) for f in felder) for o in betreten)
        abw[min(d, 10)] += 1
print("Pfad %s gegen Spur %s: %d Wegplaene mit mindestens 5 danach betretenen Feldern" % (sys.argv[1], sys.argv[2], n))
print("groesster Abstand des wirklichen Weges vom gelesenen Plan (Felder: Plaene; 10 = 10 und mehr):", sorted(abw.items()))
print("jedes betretene Feld auf dem Plan: %d von %d | hoechstens 2 Felder daneben: %d von %d" % (abw[0], n, sum(v for k, v in abw.items() if k <= 2), n))
