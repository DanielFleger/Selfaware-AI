"""Deckung durch Einheiten messen (Daniel 22.11.2026 17:54 "dieser assassine checkt nicht dass er hier sicher ist wenn er einfach hinter dem
holzfaeller wartet", 17:55 "Messen lassen").

Die Sichtlinien-Funktion des Spiels (computeLineOfSightDistance 0x00402e20) prueft nur Karte und Gebaeude, keine Einheiten. Gemessen wird hier,
ob Einheiten trotzdem schuetzen: je Paar (feindlicher Fussschuetze, eigene Einheit bis REICH Felder) alle SCHRITT Takte, ob eine andere
feindliche Einheit auf der Linie steht (Bresenham, +-1 Feld) und ob unsere Einheit im Nahkampf ist (nahziel oder nahangreifer gesetzt) -
und ob genau dieser Schuetze sie in den naechsten SCHRITT Takten traf (Trefferliste der Takt-Spur). Gebaeude stehen nicht in der Spur: ihre
Deckung ist in allen Gruppen gleich verteilt.

Aufruf: python -m selfaware.tools.analysis.deckung_messen <samurai_spur.log> <ab_zeile> [<eigener_spieler>]
"""

import collections
import math
import sys

SCHUETZEN = {22, 23, 70}  # Fussschuetzen mit Bogen/Armbrust (sicht.SCHUETZE_ART)
REICH = 40
SCHRITT = 4


def linie(a, b):
    x0, y0 = a
    x1, y1 = b
    dx, dy = abs(x1 - x0), -abs(y1 - y0)
    sx, sy = (1 if x0 < x1 else -1), (1 if y0 < y1 else -1)
    err, aus = dx + dy, []
    while (x0, y0) != (x1, y1):
        e2 = 2 * err
        if e2 >= dy:
            err += dy
            x0 += sx
        if e2 <= dx:
            err += dx
            y0 += sy
        if (x0, y0) != (x1, y1):
            aus.append((x0, y0))
    return aus


def messen(pfad, ab, sp=2):
    stand = {}  # nr -> dict
    treffer = collections.defaultdict(set)  # (tick, ziel) -> Angreifer
    zaehler = collections.Counter()  # (dazwischen, nahkampf) -> [Paare]
    getroffen = collections.Counter()
    letzter = None

    def auswerten(t):
        eigene = [e for e in stand.values() if e["b"] == sp]
        feinde = [e for e in stand.values() if e["b"] not in (0, sp)]
        schuetzen = [e for e in feinde if e["typ"] in SCHUETZEN]
        andere = {(e["x"], e["y"]) for e in feinde if e["typ"] not in SCHUETZEN}
        for u in eigene:
            nah = u["nahziel"] != 0 or u["nahangreifer"] != 0
            for s in schuetzen:
                if math.hypot(s["x"] - u["x"], s["y"] - u["y"]) > REICH:
                    continue
                felder = linie((s["x"], s["y"]), (u["x"], u["y"]))
                dazw = any(
                    (fx + dx, fy + dy) in andere
                    for fx, fy in felder
                    for dx in (-1, 0, 1)
                    for dy in (-1, 0, 1)
                )
                k = (dazw, nah)
                zaehler[k] += 1
                if any(s["nr"] in treffer.get((t + d, u["nr"]), ()) for d in range(SCHRITT)):
                    getroffen[k] += 1

    zeilen = []
    for i, z in enumerate(open(pfad, encoding="utf-8", errors="replace"), 1):
        if i < ab:
            continue
        zeilen.append(z)
    # erst alle Treffer einlesen, dann die Lage je Takt nachbauen
    for z in zeilen:
        if "| treffer" not in z:
            continue
        t = z.split()
        try:
            tick, nr = int(t[0]), int(t[1])
        except ValueError:
            continue
        rest = z.split("von [", 1)[1].split("]", 1)[0]
        treffer[(tick, nr)] = {
            int(x) for x in rest.replace(",", " ").split() if x.strip().lstrip("-").isdigit()
        }
    for z in zeilen:
        t = z.split()
        if not t:
            continue
        if t[0] == "spur":  # neue Partie
            stand.clear()
            letzter = None
            continue
        if not t[0].isdigit():
            continue
        tick = int(t[0])
        if letzter is None:
            letzter = tick
        while tick - letzter >= SCHRITT:
            letzter += SCHRITT
            auswerten(letzter)
        if len(t) >= 3 and t[2] == "weg":
            stand.pop(t[1], None)
            continue
        if len(t) < 17:
            continue
        stand[t[1]] = dict(
            nr=int(t[1]),
            b=int(t[2]),
            typ=int(t[3]),
            x=int(t[4]),
            y=int(t[5]),
            nahziel=int(t[15]),
            nahangreifer=int(t[16]),
        )
    return zaehler, getroffen


if __name__ == "__main__":
    z, g = messen(sys.argv[1], int(sys.argv[2]), int(sys.argv[3]) if len(sys.argv) > 3 else 2)
    print(
        "Paare (Fussschuetze, eigene Einheit bis %d Felder), alle %d Takte; Treffer = genau dieser Schuetze traf in den %d Takten"
        % (REICH, SCHRITT, SCHRITT)
    )
    for dazw in (False, True):
        for nah in (False, True):
            k = (dazw, nah)
            n, h = z[k], g[k]
            print(
                "  Einheit dazwischen %-5s | im Nahkampf %-5s | Paare %7d | getroffen %6d | Quote %.3f %%"
                % (dazw, nah, n, h, 100.0 * h / n if n else 0)
            )
