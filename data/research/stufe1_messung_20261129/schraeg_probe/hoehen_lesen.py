# -*- coding: utf-8 -*-
"""Daniel 30.11.2026 20:55 "ja hauptsache du hast 100% oder so nah wie möglich an 100% vorhersage in dem szenario und in jedem": the
height of every tile of the loaded map (peek only, nothing written), so the model can walk with the game's slope rule (gruppe.rs
hang_stufe, calculateUnitMovementSpeed 0x0052F7E0).

Reads the row table (welt.rs ZEILEN 0x023372F8: 400 rows x (first x, first tile number, -)) and the HeightLayer (TileMapState
0x01A93208 + 0x29FA30, one byte per tile, bau.rs T_HOEHE) and the LogicLayer word (+0x165160, 4 bytes per tile; bit 0x800000 = slope
rule skipped, gruppe.rs HANG_AUS). Writes hoehen.json: {"zeilen": [[x0, start], ...], "hoehe": [...80400], "logik_hang_aus": [tiles]}.
"""

import json
import os
import sys

from selfaware.game.ucp import shc

ZEILEN, N_ZEILEN = 0x023372F8, 400          # source: welt.rs:43-44
TILEMAP = 0x01A93208                         # source: bau.rs DAT_TileMapState
HOEHE = TILEMAP + 0x29FA30                   # source: bau.rs T_HOEHE (struktur_TileMapState.txt:24)
LOGIK = TILEMAP + 0x165160                   # source: Wissensstand LogicLayer +0x165160 (bau.rs T_LOGIK)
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


zw = lies_worte(ZEILEN, N_ZEILEN * 3)
zeilen = [[zw[3 * y] - (1 << 32) if zw[3 * y] >= 1 << 31 else zw[3 * y], zw[3 * y + 1]] for y in range(N_ZEILEN)]
hw = lies_worte(HOEHE, FELDER // 4)
hoehe = [b for w in hw for b in w.to_bytes(4, "little")][:FELDER]
lw = lies_worte(LOGIK, FELDER)
hang_aus = [t for t, w in enumerate(lw) if w & 0x800000]
ziel = os.path.join(os.path.dirname(os.path.abspath(__file__)), "hoehen.json")
json.dump({"zeilen": zeilen, "hoehe": hoehe, "logik_hang_aus": hang_aus}, open(ziel, "w"))
print("zeilen", len(zeilen), "felder", len(hoehe), "hoehe min/max", min(hoehe), max(hoehe), "hang_aus felder", len(hang_aus))
sys.exit(0)
