# -*- coding: utf-8 -*-
"""Step 2 of the food test (#367): what an apple farm, a granary and a hovel cost in a normal (castle builder) game.
Daniel 29.11.2026 19:24 "Ja, Schritt 2"; plan sheet SAI_2026-11-29_plan-nahrung.html point 5 ("Alles passt" 19:08).

Precondition: the green map from step 1 (green_map.py) is open in the editor.
Expectation from the cost table read in the game (data/research/siegethat_kosten_20261129/building_costs_memory.json):
apple farm 3 wood + 15 gold, granary 5 wood, hovel 5 wood. Steelman: the gold column was only confirmed in Siege That; the
normal game may take wood only (macro/eroeffnung.py KOSTEN has apple = 3 wood, no gold).

Steps: an existing auto_backup_map.map is moved aside; start goods 50 wood and 100 gold (test values, marked); keep and stockpile
for player 1 (as wall_rows_castle_builder.prepare); "play test" (button 0x1F) - it saves the map as auto_backup_map.map, which is
kept as gruene_karte.map; wait until the start goods have arrived; then build each building once (command 28 via "baue", sizes from
the building catalog as in game/ucp/bauen.py) and read wood and gold before and after, plus the new own buildings.

Call: SHC_INSTANZ=team-liga PYTHONPATH=src python -m selfaware.tools.experiments.food_costs_probe <folder>
"""

import io
import json
import os
import shutil
import sys
import time

from selfaware.game.ucp import shc
from selfaware.game.ucp.drehwert import drehwert
from selfaware.tools.experiments import wall_rows_castle_builder as W

SP = 1
PD = 0x0115BDF8 + SP * 0x39F4
WOOD, GOLD = 2, 15
START = {WOOD: 50, GOLD: 100}  # test values, marked in the journal
BUILDS = [
    ("apple_farm", 72, (200, 176), 10),
    ("granary", 80, (190, 196), 4),
    ("hovel", 54, (198, 196), 4),
]


def goods():
    r = shc.lesen(
        [
            (PD + 0x4D0 + WOOD * 4, 1),
            (PD + 0x4D0 + GOLD * 4, 1),
            (PD + 0x46C + WOOD * 4, 1),
            (PD + 0x46C + GOLD * 4, 1),
        ]
    )
    return {
        "wood": W.s32(r[PD + 0x4D0 + WOOD * 4][0]),
        "gold": W.s32(r[PD + 0x4D0 + GOLD * 4][0]),
        "start_wood_left": W.s32(r[PD + 0x46C + WOOD * 4][0]),
        "start_gold_left": W.s32(r[PD + 0x46C + GOLD * 4][0]),
    }


def own():
    return {(g["nr"], g["typ"], g["x"], g["y"]) for g in W.buildings(SP) if g.get("besitzer") == SP}


def main(folder):
    os.makedirs(folder, exist_ok=True)
    journal = os.path.join(folder, "food_costs.jsonl")

    def note(**k):
        k["time"] = time.strftime("%H:%M:%S")
        io.open(journal, "a", encoding="utf-8").write(json.dumps(k, ensure_ascii=False) + "\n")
        print(json.dumps(k, ensure_ascii=False)[:400], flush=True)

    r = shc.lesen([(W.GAME_MODE, 1), (W.MAP_TYPE, 1)])
    mode = W.s32(r[W.GAME_MODE][0])
    note(
        step="precondition",
        game_mode_2=mode,
        map_type=W.s32(r[W.MAP_TYPE][0]),
        expected_game_mode_2=W.EDITOR,
    )
    if mode != W.EDITOR:
        return 1
    note(step="auto_map_moved", to=W.move_aside_auto_map(folder))
    shc.senden([{"pause": True}], 2.0)
    shc.senden([{"poke": W.START_GOODS + k * 4, "wert": v} for k, v in START.items()], 1.0)
    note(step="start_goods_set_for_test", wood=START[WOOD], gold=START[GOLD])
    for at, mapper, size, name in (
        (W.KEEP_AT, W.KEEP_MAPPER, W.KEEP_SIZE, "keep"),
        (W.PILE_AT, W.PILE_MAPPER, W.PILE_SIZE, "stockpile"),
    ):
        shc.senden(
            [
                {
                    "setzeGebaeude": {
                        "spieler": SP,
                        "x": at[0],
                        "y": at[1],
                        "mapper": mapper,
                        "groesse": size,
                    }
                }
            ],
            2.0,
            bis="SETZE GEBAEUDE",
        )
        note(step="placed", what=name, at=at, mapper=mapper)
    before = shc.zustand().get("ansicht")
    shc.senden([{"knopf": "MapEditorProperties_MainButtons", "nr": 0x1F}], 3.0)
    view = shc.warte_ansicht(lambda v: v != before, frist=30.0)["ansicht"]
    saved = None
    for src in W.AUTO_MAPS:
        if os.path.exists(src):
            saved = os.path.join(folder, "gruene_karte.map")
            shutil.copy2(src, saved)
            break
    r = shc.lesen([(W.GAME_MODE, 1)])
    note(
        step="play_test",
        view_before=before,
        view_after=view,
        game_mode_2=W.s32(r[W.GAME_MODE][0]),
        map_saved=saved,
    )
    shc.senden([{"pause": True}], 2.0)
    for _ in range(20):  # start goods arrive one piece every 4 ticks (UpdateStockpile)
        W.run_ticks(50)
        g = goods()
        if g["start_wood_left"] <= 0 and g["start_gold_left"] <= 0:
            break
    note(step="start_goods_arrived", tick=W.tick(), **goods())
    for name, mapper, (x, y), size in BUILDS:
        b, before_own = goods(), own()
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
        a, after_own = goods(), own()
        note(
            step=name,
            mapper=mapper,
            at=[x, y],
            size=size,
            new_buildings=sorted(after_own - before_own),
            paid={k: b[k] - a[k] for k in ("wood", "gold")},
            before=b,
            after=a,
        )
    return 0


if __name__ == "__main__":
    sys.exit(main(*sys.argv[1:]))
