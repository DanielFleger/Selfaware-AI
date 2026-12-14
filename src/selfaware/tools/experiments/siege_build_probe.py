# -*- coding: utf-8 -*-
"""Lauf 2 (#367): what siege buildings cost and how the ledger books them. Daniel 29.11.2026 17:47 "Ja, Lauf 2 starten".

Expectations (sheet SAI_2026-11-29_liste-rest.html, 17:45): siege tent and tower buildings pay through
processPlacementResourceLossForBuildingType -> out_build_building; a brazier in a normal game costs nothing (CommandSpawnEntity
pays only in Siege That). Reloading a catapult and taking an engine off a tower are NOT run here - their game commands are not
known yet. Mappers: OpenSHC MappersEnum (CATAPULT 190, TOWER4 113, MANGONEL 210).

A fresh castle builder test map (prepare, Kern 181 via SAI_KERN), gold set to 2000 for the test (marked; the ledger books it as
unknown). Every build: gold, stone, wood before/after and the new own buildings; at the end the ledger is compared with the
measured changes.

Call (game in any state): SHC_INSTANZ=team-liga SAI_KERN=samurai_kern_181.dll PYTHONPATH=src
      python -m selfaware.tools.experiments.siege_build_probe <folder>
"""

import io
import json
import os
import shutil
import sys

from selfaware.game.ucp import shc
from selfaware.game.ucp.drehwert import drehwert
from selfaware.tools.experiments import wall_rows_castle_builder as W

SP = 1
PD = 0x0115BDF8 + SP * 0x39F4
WARES = {"wood": 2, "stone": 4, "gold": 15}
BUILDS = [
    ("siege_tent_catapult", 190, (200, 200), 3),
    ("square_tower", 113, (210, 200), 4),
    ("mangonel_on_tower", 210, (211, 201), 1),
]


def wares():
    r = shc.lesen([(PD + 0x4D0 + w * 4, 1) for w in WARES.values()])
    return {k: W.s32(r[PD + 0x4D0 + w * 4][0]) for k, w in WARES.items()}


def own():
    return {(g["nr"], g["typ"]) for g in W.buildings(SP) if g.get("besitzer") == SP}


def main(folder):
    os.makedirs(folder, exist_ok=True)
    journal = os.path.join(folder, "siege_build.jsonl")

    def note(**k):
        io.open(journal, "a", encoding="utf-8").write(json.dumps(k, ensure_ascii=False) + "\n")
        print(json.dumps(k, ensure_ascii=False)[:300], flush=True)

    W.prepare(SP, folder, note)
    shc.senden([{"pause": True}], 2.0)
    shc.senden([{"poke": PD + 0x4D0 + 15 * 4, "wert": 2000}], 1.0)  # test setup, marked
    W.run_ticks(3)
    note(step="gold_set_for_test", **wares())
    for name, mapper, (x, y), size in BUILDS:
        b, before = wares(), own()
        soll = drehwert(mapper)  # B-144
        shc.senden(
            [
                {
                    "player": SP,
                    "baue": {"mapper": mapper, "x": x, "y": y, "groesse": size, "richtung": soll},
                }
            ],
            1.0,
        )
        W.run_ticks(10)
        a, after = wares(), own()
        note(
            step=name,
            mapper=mapper,
            new_buildings=sorted(after - before),
            paid={k: b[k] - a[k] for k in b},
            before=b,
            after=a,
        )
    b = wares()
    W.command(SP, 69, [SP, 205 * 8, 210 * 8, 8, 14, 1])
    W.run_ticks(5)
    a = wares()
    note(step="brazier_normal_game", expected_gold_paid=0, paid={k: b[k] - a[k] for k in b})
    tick_now = shc.zustand().get("tick")
    W.run_ticks(110)
    goods = os.path.join(W.B.SPIEL, "ucp", "villagestudio", "kern_goods.txt")
    text = io.open(goods, encoding="utf-8").read()
    ticks = [int(t.split("=")[1]) for t in text.split() if t.startswith("tick=")]
    note(step="ledger", fresh=bool(ticks) and max(ticks) >= tick_now)
    shutil.copy2(goods, os.path.join(folder, "kern_goods.txt"))
    return 0


if __name__ == "__main__":
    sys.exit(main(*sys.argv[1:]))
