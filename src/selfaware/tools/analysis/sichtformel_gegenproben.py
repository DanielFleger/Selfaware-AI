"""Steelman tests for the line-of-sight port (Daniel 22.11.2026 18:30: "wir muessen auch steelmans machen nicht nur strawmans").

Writes the predictions BEFORE any run (pre-registration): for every case the exact unit tiles, the building and what the port predicts
(frei / gedeckt). The cases are chosen where the port is most likely to break: shadow edges, a line that only grazes tower corners,
farm house vs field, the hunter's hut directly behind, a unit inside a footprint. Refutation, fixed now: one wrong prediction = the port
is wrong or incomplete.

Run: PYTHONPATH=src python -m selfaware.tools.analysis.sichtformel_gegenproben <grundrisse.json> <hoehentabelle.txt> <out.json>
"""

import json
import sys

from selfaware.services import sichtlinie_spiel as S
from selfaware.tools.analysis.sichtformel_pruefen import STELLE, Karte, tabelle_lesen

ANKER = (0, 0)  # building anchor; the run shifts every case to its own free place


def frei(k, tab, schuetzen, ziel):
    z = (ziel[0] * 8 + STELLE, ziel[1] * 8 + STELLE, ziel)
    return any(
        S.schuss_frei(k, tab, (s[0] * 8 + STELLE, s[1] * 8 + STELLE, s), z) for s in schuetzen
    )


def fall(k, tab, gruppe, name, typ, schuetzen, ziel, warum):
    return {
        "gruppe": gruppe,
        "name": name,
        "gebaeude": typ,
        "anker": ANKER,
        "schuetzen": schuetzen,
        "ziel": ziel,
        "vorhersage": "frei" if frei(k, tab, schuetzen, ziel) else "gedeckt",
        "warum": warum,
    }


def main(gpfad, tpfad, ziel_datei):
    g = json.load(open(gpfad, encoding="utf-8"))
    tab = tabelle_lesen(tpfad)
    aus = []

    # A: shadow edge behind the woodcutter's hut (3x3 at 0..2): shooters 10 east, target 3 west, every row from -4 to +6
    k = Karte()
    k.setze(g["3"], ANKER, 1)
    for dy in range(-4, 7):
        aus.append(
            fall(
                k,
                tab,
                "A Schattenkante",
                "Holzfaeller, Ziel 3 links, Zeile %+d" % dy,
                3,
                [(12, 1)],
                (-3, dy),
                "Wo endet der Schatten hinter der Huette? Ein Schuetze in der Mittelzeile, Ziel Zeile fuer Zeile versetzt.",
            )
        )
    # B: diagonal past the hut corner, target 1..5 diagonal behind the corner
    for d in range(1, 6):
        aus.append(
            fall(
                k,
                tab,
                "B Schraeg an der Ecke",
                "Holzfaeller, Schuetze schraeg rechts unten, Ziel %d schraeg links oben" % d,
                3,
                [(2 + 6, 2 + 6)],
                (-d, -d),
                "Linie genau ueber die Diagonale der Huette.",
            )
        )
    # C: lines that only graze a corner tile (geometrically) - the game samples the line every 2 micro steps and can skip a grazed
    # corner. Found by search (random lines, fixed seed): every case where the port says "frei" although the straight segment touches
    # a building tile, plus the same number of grazing lines the port calls "gedeckt" as control. Range: span <= 34 tiles.
    import math
    import random

    def felder(s_, z_):
        (x0, y0), (x1, y1) = s_, z_
        return {
            (math.floor(x0 + (x1 - x0) * i / 600), math.floor(y0 + (y1 - y0) * i / 600))
            for i in range(1, 600)
        }

    for t, n_frei in (("74", 4), ("3", 4)):
        k = Karte()
        k.setze(g[t], ANKER, 1)
        geb = {(f[0], f[1]) for f in g[t]["felder"] if f[3] and f[5] == int(t)}
        rnd = random.Random(1)
        fr, ge = [], []
        for _ in range(40000):
            s_ = (rnd.randint(-14, 16), rnd.randint(-14, 16))
            z_ = (rnd.randint(-14, 16), rnd.randint(-14, 16))
            if not 8 <= max(abs(s_[0] - z_[0]), abs(s_[1] - z_[1])) <= 34 or s_ in geb or z_ in geb:
                continue
            if any(abs(p[0] - 1) <= 2 and abs(p[1] - 1) <= 2 for p in (s_, z_)):
                continue
            beruehrt = felder(s_, z_) & geb
            if not beruehrt or len(beruehrt) > 1:
                continue
            (fr if frei(k, tab, [s_], z_) else ge).append((s_, z_, sorted(beruehrt)))
        for s_, z_, b_ in fr[:n_frei] + ge[:2]:
            aus.append(
                fall(
                    k,
                    tab,
                    "C Ecke gestreift",
                    "%s, Linie streift nur Feld %s" % (g[t]["name"], b_[0]),
                    int(t),
                    [s_],
                    z_,
                    "Gerade Strecke beruehrt genau ein Gebaeudefeld; das Spiel prueft nur jeden 2. Feinschritt.",
                )
            )
        print(g[t]["name"], "gestreifte Linien: frei", len(fr), "gedeckt", len(ge))
    # D: apple farm: behind the farm house (3x3 corner) vs behind the field
    k = Karte()
    k.setze(g["32"], ANKER, 1)
    for name, s, z in (
        ("Apfelplantage, hinter dem Bauernhaus", (12, 1), (-2, 1)),
        ("Apfelplantage, hinter dem Acker (Mitte)", (14, 5), (-2, 5)),
        ("Apfelplantage, direkt am Acker (1 Feld)", (14, 6), (-1, 6)),
    ):
        aus.append(
            fall(
                k,
                tab,
                "D Farm",
                name,
                32,
                [s],
                z,
                "Nur das Bauernhaus hat Hoehe 40, der Acker zaehlt als Boden.",
            )
        )
    # E: hunter's hut, target directly behind (Daniel: the closest is the safest)
    k = Karte()
    k.setze(g["7"], ANKER, 1)
    for gap in (1, 2):
        aus.append(
            fall(
                k,
                tab,
                "E Jaegerhuette",
                "Jaegerhuette, Ziel %d Feld dahinter" % gap,
                7,
                [(4, 1)],
                (-gap, 1),
                "Die Sichtlinie nimmt bei der Jaegerhuette keine Gebaeudehoehe (Fall 7 in returnSomeHeight).",
            )
        )
    # F: target inside the footprint - formula says free; measured 18:15: 6 of 17 hit. Watch the shooter state, not only hits.
    k = Karte()
    k.setze(g["3"], ANKER, 1)
    aus.append(
        fall(
            k,
            tab,
            "F Im Grundriss",
            "Holzfaeller, Ziel auf einem Huettenfeld (0,2)",
            3,
            [(10, 2)],
            (0, 2),
            "Sicht frei laut Formel - schiesst der Bogenschuetze (Zustand 6), auch wenn kein Treffer ankommt?",
        )
    )
    json.dump(aus, open(ziel_datei, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    for a in aus:
        print("%-16s %-62s -> %s" % (a["gruppe"], a["name"], a["vorhersage"]))


if __name__ == "__main__":
    main(*sys.argv[1:])
