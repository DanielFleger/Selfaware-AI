# -*- coding: utf-8 -*-
"""Tiles of the loaded map that no farmer can cross: LogicLayer bit 0x400 (building squares - farm house 3x3, granary 4x4, market 5x5,
hut 4x4, keep; measured on lauf40q, karte_40q.json 30.11.2026). Peek only, nothing written. Used by kartenpaket.py (#367)."""

from selfaware.game.ucp import shc

ZEILEN, N_ZEILEN = 0x023372F8, 400          # source: welt.rs:43-44
LOGIK = 0x01A93208 + 0x165160               # source: bau.rs DAT_TileMapState + T_LOGIK
FELDER = 80400                               # source: welt.rs:47
GEBAEUDE_BIT = 0x400                         # source: karte_40q.json - set on every building square, never on walked tiles
CHUNK = 400                                  # source: words per peek, my choice - lesen raises on a missing answer


def lies_worte(start, n):
    out = []
    stellen = [(start + 4 * k, min(CHUNK, n - k)) for k in range(0, n, CHUNK)]
    for i in range(0, len(stellen), 10):
        teil = shc.lesen(stellen[i:i + 10])
        for a, w in stellen[i:i + 10]:
            out += teil[a][:w]
    return out


def gesperrt():
    zw = lies_worte(ZEILEN, N_ZEILEN * 3)
    zeilen = [(zw[3 * y] - (1 << 32) if zw[3 * y] >= 1 << 31 else zw[3 * y], zw[3 * y + 1]) for y in range(N_ZEILEN)]
    logik = lies_worte(LOGIK, FELDER)
    out = []
    for y in range(N_ZEILEN):
        x0, start = zeilen[y]
        ende = zeilen[y + 1][1] if y + 1 < N_ZEILEN else FELDER
        for f in range(start, ende):
            if logik[f] & GEBAEUDE_BIT:
                out.append((x0 + f - start, y))
    return out
