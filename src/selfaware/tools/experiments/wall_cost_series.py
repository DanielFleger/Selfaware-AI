# -*- coding: utf-8 -*-
"""Wall cost series (#367). Daniel 29.11.2026 15:08: "es kommt ja ganz darauf an was für eine mauer ... kleiner mauer, großer
mauer, jeweils zinnen ... verschiedene höhen für treppenstufen"; 15:08 "Ja, so vorbereiten".

Per wall type (mapper, OpenSHC MappersEnum) 5 single tiles, one after the other; after every tile stone, wood, pitch and the four
remainder fields of the player data are read (partialWoodCounter +0x214C, partialStoneCounter +0x2150, stoneGainedFraction
+0x2218, woodGainedFraction +0x221A, OpenSHC PlayerData.hpp). Then every tile is erased again (command 41 on the game's tile
number) and the same values are read. Result: one line per tile and action in series.jsonl -> table type x tiles -> cost, remainder,
refund. Save "SAI V5 T51635", player 3, built-in AI of player 3 off, nothing is saved.

Call: SHC_INSTANZ=team-liga SHC_SPIELER=3 PYTHONPATH=src python -m selfaware.tools.experiments.wall_cost_series <folder>
"""

import io
import json
import os
import sys

from selfaware.game.ucp import shc
from selfaware.game.ucp.drehwert import drehwert
from selfaware.tools.experiments import l1_goods_ledger_run as L

PD = L.PD
FIELDS = {
    "wood": L.STOCK + 2 * 4,
    "stone": L.STOCK + 4 * 4,
    "pitch": L.STOCK + 7 * 4,
    "partial_wood": PD + 0x214C,
    "partial_stone": PD + 0x2150,
    "refund_frac": PD + 0x2218,
}
# mapper -> name; placed through ClickPlaceWall (25) except the pitch ditch (building placement, mapper 99)
TYPES = [
    (24, "plateau (low wall?)"),
    (25, "wall"),
    (26, "crenel"),
    (27, "stair"),
    (181, "stair1"),
    (182, "stair2"),
    (183, "stair3"),
    (184, "stair4"),
    (185, "stair5"),
    (46, "woodwall"),
    (99, "pitch ditch"),
]


def values():
    r = shc.lesen([(a, 1) for a in FIELDS.values()])
    out = {k: L.s32(r[a][0]) for k, a in FIELDS.items()}
    out["refund_frac_stone"] = out["refund_frac"] & 0xFFFF
    out["refund_frac_wood"] = (out.pop("refund_frac") >> 16) & 0xFFFF
    return out


def main(folder):
    os.makedirs(folder, exist_ok=True)
    journal = os.path.join(folder, "series.jsonl")

    def note(**k):
        io.open(journal, "a", encoding="utf-8").write(json.dumps(k, ensure_ascii=False) + "\n")
        print(json.dumps(k, ensure_ascii=False)[:300], flush=True)

    print(shc.laden(L.SAVE), flush=True)
    shc.ansicht_als(L.SP)
    for adr, val in ((0x0191DE10 + L.SP * 4, 1), (PD + 0x2300, 0), (0x0191DE7C + L.SP * 4, 0)):
        shc.senden([{"poke": adr, "wert": val}], 1.0)
    keep = next(
        g
        for g in L.buildings()
        if g.get("besitzer") == L.SP and g["typ"] in (40, 41, 42, 43, 44, 45)
    )
    for ware, times in ((L.STONE, 6), (L.WOOD, 4), (L.PITCH, 3)):  # enough stock for every type
        for _ in range(times):
            L.command(38, [0, ware])
            L.run_ticks(3)
    note(step="stock_after_buying", **values())
    spots = L.free_tiles(25, keep["x"], keep["y"] + 25, folder, radius=25)
    row = 0
    placed = []
    for mapper, name in TYPES:
        cells = [(x, y) for x, y in spots if y == spots[0][1] + 2 * row][:5]
        if len(cells) < 5:  # next free row with five tiles
            ys = sorted({y for _, y in spots})
            for yy in ys:
                c = [(x, y) for x, y in spots if y == yy][:5]
                if len(c) == 5 and all(q not in placed for q in c):
                    cells = c
                    break
        row += 1
        base = values()
        note(type=name, mapper=mapper, action="before", **base)
        for i, (x, y) in enumerate(cells, 1):
            if mapper == 99:
                soll = drehwert(99)  # B-144
                shc.senden(
                    [
                        {
                            "player": L.SP,
                            "baue": {"mapper": 99, "x": x, "y": y, "groesse": 1, "richtung": soll},
                        }
                    ],
                    1.0,
                )
            else:
                L.command(25, [x, y, x, y, mapper, 1])
            L.run_ticks(5)
            placed.append((x, y))
            note(type=name, mapper=mapper, action="place", tile=i, at=(x, y), **values())
        for i, (x, y) in enumerate(cells, 1):
            L.command(41, [L.tile(x, y), 100])
            L.run_ticks(5)
            note(type=name, mapper=mapper, action="erase", tile=i, at=(x, y), **values())


if __name__ == "__main__":
    main(*sys.argv[1:])
