# -*- coding: utf-8 -*-
"""Wall rows of 50 (#367). Daniel 29.11.2026 15:13/15:21: rows of 50 per wall type, then erase and measure when how much stone
comes back; expectation from the originals (processWallBuildingLoss, placeWalls, giveBackResourceForDestroyedBuilding): high
tiles 2 quarters each (50 -> 25 stone), wood wall 1 quarter, erase 2 x percent / 100 quarters per tile, halved below height 61.
Last step: stockpile demolished, remainders read before and after (Daniel 15:20 "ob diese teilsteine ... weggehen").
Save "SAI V5 T51635", player 3 without own AI, nothing saved. Rows via ClickPlaceWall (25) as one line of 50 tiles.

Call: SHC_INSTANZ=team-liga SHC_SPIELER=3 PYTHONPATH=src python -m selfaware.tools.experiments.wall_rows_50 <folder>
"""

import io
import json
import os
import sys

from selfaware.game.ucp import shc
from selfaware.tools.experiments import l1_goods_ledger_run as L
from selfaware.tools.experiments import wall_cost_series as W

ROWS = [
    (25, "big wall"),
    (26, "crenel beside big wall"),
    (46, "wood wall"),
    (24, "plateau"),
    (27, "stair beside big wall"),
]


def main(folder):
    os.makedirs(folder, exist_ok=True)
    journal = os.path.join(folder, "rows.jsonl")

    def note(**k):
        io.open(journal, "a", encoding="utf-8").write(json.dumps(k, ensure_ascii=False) + "\n")
        print(json.dumps(k, ensure_ascii=False)[:280], flush=True)

    print(shc.laden(L.SAVE), flush=True)
    shc.ansicht_als(L.SP)
    for adr, val in ((0x0191DE10 + L.SP * 4, 1), (L.PD + 0x2300, 0), (0x0191DE7C + L.SP * 4, 0)):
        shc.senden([{"poke": adr, "wert": val}], 1.0)
    for _ in range(50):  # 250 stone (expected need up to ~250)
        L.command(38, [0, L.STONE])
        L.run_ticks(2)
    note(step="bought", **W.values())
    keep = next(
        g
        for g in L.buildings()
        if g.get("besitzer") == L.SP and g["typ"] in (40, 41, 42, 43, 44, 45)
    )
    spots = set(W.L.free_tiles(25, keep["x"], keep["y"] + 30, folder, radius=40))
    # a free strip: first y with 50 free x in a row, then one row per type below each other (big wall row first, crenels and
    # stairs directly beside it)
    ys = sorted({y for _, y in spots})
    lines = []
    for y in ys:
        xs = sorted(x for x, yy in spots if yy == y)
        for x0 in xs:
            if all((x0 + i, y) in spots for i in range(50)) and all(
                (x0 + i, y + 1) in spots for i in range(50)
            ):
                lines.append((x0, y))
                break
        if len(lines) >= len(ROWS):
            break
    note(step="strips", strips=lines)
    built = []
    for (mapper, name), (x0, y) in zip(ROWS, lines, strict=False):
        if mapper in (26, 27):  # beside the big wall row
            x0, y = built[0][2], built[0][3] + 1
        before = W.values()
        L.command(25, [x0, y, x0 + 49, y, mapper, 50])
        L.run_ticks(15)
        after = W.values()
        note(step="build", type=name, mapper=mapper, at=(x0, y), before=before, after=after)
        built.append((mapper, name, x0, y))
    for mapper, name, x0, y in reversed(built):
        before = W.values()
        per_tile = []
        for i in range(50):
            L.command(41, [L.tile(x0 + i, y), 100])
            if i < 8 or i == 49:
                L.run_ticks(2)
                per_tile.append((i + 1, W.values()))
        L.run_ticks(10)
        note(
            step="erase",
            type=name,
            mapper=mapper,
            at=(x0, y),
            before=before,
            after=W.values(),
            first_tiles=per_tile,
        )
    piles = [g["nr"] for g in L.buildings() if g.get("besitzer") == L.SP and g["typ"] == 10]
    before = W.values()
    for nr in piles:
        shc.senden([{"player": L.SP, "abreissen": {"nr": nr}}], 1.0)
    L.run_ticks(20)
    note(step="stockpiles_demolished", piles=piles, before=before, after=W.values())


if __name__ == "__main__":
    main(*sys.argv[1:])
