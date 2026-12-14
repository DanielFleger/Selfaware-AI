# -*- coding: utf-8 -*-
"""Probe (#367): can the eye read how ripe each apple tree is? Daniel 29.11.2026 20:39 "Ja ins auge".

Tree entry (VillageStudio/lib/strukturen.txt, Tree, 156 bytes; trees[0] at 0x00F2CC38 + 28 as in logik.lua rohstoffkarte):
state +0x44, treeType +0x46, x +0x62, y +0x64, stage +0x80, stageTracker +0x84, rng1 +0x88, appleFarmID +0x8C.
Original (placeAppleTree 0x004F3560): a new apple tree gets stageTracker = rng1 & 0x1f and appleFarmID = the farm.
Check: one apple farm, then its trees: every tree with appleFarmID = farm, stageTracker == rng1 & 0x1f right after planting.

Call (scenario held at tick 0): SHC_INSTANZ=team-liga PYTHONPATH=src python -m selfaware.tools.experiments.apple_tree_probe <folder>
"""

import io
import json
import os
import struct
import sys

from selfaware.game.ucp import shc
from selfaware.game.ucp.drehwert import drehwert
from selfaware.tools.experiments import wall_rows_castle_builder as W

SP = 1
TREES = 0x00F2CC38 + 28
TREE_SIZE = 156
MAX_TREES = 0x00F2CC38 + 16  # maxTreeCount (strukturen.txt LandscapeState +16)
FARM = 72


def trees():
    n = shc.lesen([(MAX_TREES, 1)])[MAX_TREES][0]
    out = []
    for i0 in range(0, n, 50):
        stellen = [(TREES + i * TREE_SIZE, TREE_SIZE // 4) for i in range(i0, min(n, i0 + 50))]
        raw = shc.lesen(stellen, 8.0)  # time: cap only, a peek answers on its receipt
        for i, (a, _) in zip(range(i0, i0 + 50), stellen, strict=False):
            b = b"".join((int(w) & 0xFFFFFFFF).to_bytes(4, "little") for w in raw[a])

            def h(o, b=b):
                return struct.unpack_from("<h", b, o)[0]

            def d(o, b=b):
                return struct.unpack_from("<i", b, o)[0]

            if h(0x44):
                out.append(
                    {
                        "i": i,
                        "state": h(0x44),
                        "type": h(0x46),
                        "x": h(0x62),
                        "y": h(0x64),
                        "stage": d(0x80),
                        "stageTracker": d(0x84),
                        "rng1": d(0x88),
                        "farm": h(0x8C),
                    }
                )
    return out


def main(folder):
    os.makedirs(folder, exist_ok=True)
    before = {t["i"] for t in trees()}
    soll = drehwert(FARM)  # B-144
    job = {"mapper": FARM, "x": 186, "y": 322, "groesse": 10, "richtung": soll}
    shc.senden([{"player": SP, "baue": job}], 2.0)  # time: cap only, returns on the receipt
    W.run_ticks(5)
    new = [t for t in trees() if t["i"] not in before]
    for t in new:
        t["tracker_is_rng1_and_31"] = t["stageTracker"] == (t["rng1"] & 0x1F)
    farms = {t["farm"] for t in new}
    result = {
        "new_trees": len(new),
        "farms": sorted(farms),
        "all_match": all(t["tracker_is_rng1_and_31"] for t in new),
        "trees": new,
    }
    io.open(os.path.join(folder, "apple_trees.json"), "w", encoding="utf-8").write(
        json.dumps(result, indent=1)
    )
    print(
        json.dumps({k: v for k, v in result.items() if k != "trees"}),
        [(t["stageTracker"], t["rng1"] & 31) for t in new][:12],
    )
    return 0 if new and result["all_match"] else 1


if __name__ == "__main__":
    sys.exit(main(*sys.argv[1:]))
