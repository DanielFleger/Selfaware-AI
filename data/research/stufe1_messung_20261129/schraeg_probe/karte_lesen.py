# -*- coding: utf-8 -*-
"""Daniel 30.11.2026 21:20 "Ja, fahren": the map of the loaded game for the farmers' detours (peek only, nothing written).

Reads the row table (welt.rs ZEILEN), the LogicLayer (TileMapState +0x165160, 4 bytes per tile) and the BuildingLayer (+2107824,
2 bytes per tile, struktur_TileMapState via bau.rs) in a box around the farms and writes karte_<name>.json:
{"box": [x0, y0, x1, y1], "logik": {"x,y": word}, "gebaeude": {"x,y": id}}. Call: karte_lesen.py <name> x0 y0 x1 y1
"""

import json
import os
import sys

from selfaware.game.ucp import shc

ZEILEN, N_ZEILEN = 0x023372F8, 400          # source: welt.rs:43-44
TILEMAP = 0x01A93208                         # source: bau.rs DAT_TileMapState
LOGIK = TILEMAP + 0x165160                   # source: Wissensstand LogicLayer +0x165160 (bau.rs T_LOGIK)
GEBAEUDE = TILEMAP + 2107824                 # source: Wissensstand BuildingLayer +2107824 (bau.rs T_GEBAEUDE)
FELDER = 80400                               # source: welt.rs:47
CHUNK = 400                                  # source: words per peek, my choice - checked by the answer (lesen raises on a missing peek)


def lies_worte(start, n):
    out = []
    stellen = [(start + 4 * k, min(CHUNK, n - k)) for k in range(0, n, CHUNK)]
    for i in range(0, len(stellen), 10):
        teil = shc.lesen(stellen[i:i + 10])
        for a, w in stellen[i:i + 10]:
            out += teil[a][:w]
    return out


def main(name, x0, y0, x1, y1):
    x0, y0, x1, y1 = map(int, (x0, y0, x1, y1))
    zw = lies_worte(ZEILEN, N_ZEILEN * 3)
    zeilen = [(zw[3 * y] - (1 << 32) if zw[3 * y] >= 1 << 31 else zw[3 * y], zw[3 * y + 1]) for y in range(N_ZEILEN)]
    logik = lies_worte(LOGIK, FELDER)
    gw = lies_worte(GEBAEUDE, FELDER // 2)
    geb = [h for w in gw for h in (w & 0xFFFF, w >> 16)][:FELDER]

    def feld(x, y):
        rx, start = zeilen[y]
        ende = zeilen[y + 1][1] if y + 1 < N_ZEILEN else FELDER
        f = start + x - rx
        return f if x >= rx and f < ende else None

    lg, gb = {}, {}
    for y in range(y0, y1 + 1):
        for x in range(x0, x1 + 1):
            f = feld(x, y)
            if f is not None:
                lg["%d,%d" % (x, y)] = logik[f]
                gb["%d,%d" % (x, y)] = geb[f]
    ziel = os.path.join(os.path.dirname(os.path.abspath(__file__)), "karte_%s.json" % name)
    json.dump({"box": [x0, y0, x1, y1], "logik": lg, "gebaeude": gb}, open(ziel, "w"))
    print(ziel, "felder", len(lg), "mit gebaeude", sum(1 for v in gb.values() if v))


if __name__ == "__main__":
    main(*sys.argv[1:])
