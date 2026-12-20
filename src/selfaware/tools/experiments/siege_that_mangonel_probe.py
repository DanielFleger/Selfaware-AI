# -*- coding: utf-8 -*-
"""Probe (#367): put one mangonel on an own tower the original way. Daniel 29.11.2026 18:15 "Ja, Mange setzen".

Original (shc-lexicon/data/research/funktionswissen/eingang): the build menu's handler MenuItemActionHandler_InGameMenu_TriggerPlaceBuildingCommand
0x004451C0 sends command GCT_SIEGE_TENT (Nr 42 in data/research/befehlstabelle.txt, ClickPlaceSiegeTent 0x004827E0) with
param0 = (tower.x + 2) * 8 + 4, param1 = (tower.y + 2) * 8 + 4, param2 = height byte at that tile (0x01D32C38 + tile),
param3 = unit type 0x29 (mangonel) or 0x3D (ballista); only on BT_TOWER4 (77) / BT_TOWER5 (78) of the own player.
ClickPlaceSiegeTent spawns the unit and pays via processPlacementResourceLossForBuildingType(BT_MANGONEL).

Expectation: one more unit of type 0x29 for the player, gold budget lower by the table price (entry 86).
Call (game running, own tower present): SHC_INSTANZ=team-liga PYTHONPATH=src
      python -m selfaware.tools.experiments.siege_that_mangonel_probe <folder> [tower_nr] [unit_type]
"""

import io
import json
import os
import sys

from selfaware.game.ucp import shc
from selfaware.tools.experiments import wall_rows_castle_builder as W

SP = 1
PD = 0x0115BDF8 + SP * 0x39F4
HEIGHTS = 0x01D32C38
TOWERS = (77, 78)  # BT_TOWER4, BT_TOWER5
MANGONEL, BALLISTA = 0x29, 0x3D
SIEGE_TENT_COMMAND = 42


def money():
    addrs = {
        "gold": PD + 0x4D0 + 15 * 4,
        "start_gold": PD + 0x46C + 15 * 4,
        "stone": PD + 0x4D0 + 4 * 4,
        "start_stone": PD + 0x46C + 4 * 4,
    }
    r = shc.lesen([(a, 1) for a in addrs.values()])
    return {k: W.s32(r[a][0]) for k, a in addrs.items()}


def main(folder, tower_nr="", unit_type=str(MANGONEL)):
    os.makedirs(folder, exist_ok=True)
    journal = os.path.join(folder, "mangonel.jsonl")

    def note(**k):
        io.open(journal, "a", encoding="utf-8").write(json.dumps(k, ensure_ascii=False) + "\n")
        print(json.dumps(k, ensure_ascii=False)[:400], flush=True)

    unit_type = int(unit_type, 0)
    own = [g for g in W.buildings(SP) if g.get("besitzer") == SP and g["typ"] in TOWERS]
    tower = next((g for g in own if not tower_nr or g["nr"] == int(tower_nr)), None)
    if tower is None:
        note(step="no_tower", towers=own)
        return 1
    x, y = tower["x"] + 2, tower["y"] + 2
    t = W.tile(x, y)
    h = shc.lesen([(HEIGHTS + (t & ~3), 1)])[HEIGHTS + (t & ~3)][0]
    height = (int(h) & 0xFFFFFFFF) >> (8 * (t & 3)) & 0xFF
    units_before = shc.einheiten_zaehlen().get((SP, unit_type), 0)
    before = money()
    vals = [x * 8 + 4, y * 8 + 4, height, unit_type]
    note(
        step="before",
        tower=tower,
        tile=t,
        height=height,
        units=units_before,
        command=SIEGE_TENT_COMMAND,
        values=vals,
        **before,
    )
    W.command(SP, SIEGE_TENT_COMMAND, vals)
    W.run_ticks(10)
    after = money()
    units_after = shc.einheiten_zaehlen().get((SP, unit_type), 0)
    note(
        step="after",
        units=units_after,
        new_units=units_after - units_before,
        paid={k: before[k] - after[k] for k in before},
        **after,
    )
    return 0 if units_after > units_before else 2


if __name__ == "__main__":
    sys.exit(main(*sys.argv[1:]))
