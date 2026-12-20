# -*- coding: utf-8 -*-
"""The food scenario map (#367). Daniel 29.11.2026 19:34 "Einfach ein burgenbaukarte voll gründ du startest mit 100 beliebheit und
genug um 10 farmen bauen zu können und bauern zu versorgen", 19:35 "und halt genug noch für einen kornspeicher und markt",
19:37 "sagen wir 20 Äpfel startnahrung", 19:40 "eine Burgebaukarte 400x400 Keep realstisch platziert z.B: unten links . dann
lade die karte im Burgenbaumodus".

Start goods (measured 29.11.2026 19:25 and 19:38 in castle builder): 10 apple farms 30 wood + 150 gold, granary 5 wood, market
free; the keep (type 41) houses 10 (BuildingDefinedData 0x5B7974 + 10948), one apple farm employs 1 -> the keep alone houses the 10
farmers; 5 wood more for one hovel as a buffer (hovel houses 8). Apples 20. Start popularity: a new editor map has 100
(setStartingYearAndStartingResources 0x004BE590), left as it is.

Steps: auto_backup_map.map moved aside; new 400x400 editor map "just build"; whole map grass (green_map, command 21); start goods
in the map properties; keep and stockpile for player 1; "play test" writes the map (writeMapOrSaveFile) as auto_backup_map.map,
which is copied under NAME into the same maps folder (the castle builder map choice lists that folder, seen 19:45) and into the
run folder. Then back to the main menu.

Call: SHC_INSTANZ=team-liga PYTHONPATH=src python -m selfaware.tools.experiments.food_scenario_map <folder> <keep_x> <keep_y>
"""

import io
import json
import os
import shutil
import sys
import time

from selfaware.game.ucp import shc
from selfaware.tools.experiments import green_map as G
from selfaware.tools.experiments import wall_rows_castle_builder as W

SP = 1
NAME = "SAI Gruen 10 Farmen"
WOOD, GOLD, APPLES = 2, 15, 13
START = {WOOD: 40, GOLD: 150, APPLES: 20}


def main(folder, keep_x, keep_y):
    keep = (int(keep_x), int(keep_y))
    pile = (keep[0], keep[1] + 10)
    os.makedirs(folder, exist_ok=True)
    journal = os.path.join(folder, "scenario_map.jsonl")

    def note(**k):
        k["time"] = time.strftime("%H:%M:%S")
        io.open(journal, "a", encoding="utf-8").write(json.dumps(k, ensure_ascii=False) + "\n")
        print(json.dumps(k, ensure_ascii=False)[:300], flush=True)

    note(step="auto_map_moved", to=W.move_aside_auto_map(folder))
    note(step="editor", result=shc.editor("4", "1"))
    shc.senden([{"pause": True}], 2.0)
    valid_rows = G.rows()
    centres = [
        (x, y)
        for y in range(G.STEP // 2, G.SIZE, G.STEP)
        for x in range(G.STEP // 2, G.SIZE, G.STEP)
        if x in valid_rows[y]
    ]
    G.paint(centres, G.BRUSH_BIG, note)
    time.sleep(2.0)
    counts, missing = G.survey(valid_rows, folder, "after_grid")
    if missing:
        G.paint(missing, G.BRUSH_ONE, note)
        time.sleep(2.0)
        counts, missing = G.survey(valid_rows, folder, "after_fill")
    note(step="green", **counts)
    if missing:
        return 1
    shc.senden([{"poke": W.START_GOODS + k * 4, "wert": v} for k, v in START.items()], 1.0)
    r = shc.lesen([(W.START_GOODS + k * 4, 1) for k in START])
    note(
        step="start_goods",
        wood=W.s32(r[W.START_GOODS + WOOD * 4][0]),
        gold=W.s32(r[W.START_GOODS + GOLD * 4][0]),
        apples=W.s32(r[W.START_GOODS + APPLES * 4][0]),
    )
    for at, mapper, size, name in (
        (keep, W.KEEP_MAPPER, W.KEEP_SIZE, "keep"),
        (pile, W.PILE_MAPPER, W.PILE_SIZE, "stockpile"),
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
        note(step="placed", what=name, at=list(at), mapper=mapper)
    note(
        step="own_buildings",
        own=[
            (g["nr"], g["typ"], g["x"], g["y"]) for g in W.buildings(SP) if g.get("besitzer") == SP
        ],
    )
    before = shc.zustand().get("ansicht")
    shc.senden([{"knopf": "MapEditorProperties_MainButtons", "nr": 0x1F}], 3.0)
    view = shc.warte_ansicht(lambda v: v != before, frist=30.0)["ansicht"]
    saved = []
    for src in W.AUTO_MAPS:
        if os.path.exists(src):
            for dst in (
                os.path.join(os.path.dirname(src), NAME + ".map"),
                os.path.join(folder, NAME + ".map"),
            ):
                if os.path.exists(dst):
                    raise SystemExit("exists, nothing overwritten: %s" % dst)
                shutil.copy2(src, dst)
                saved.append(dst)
            break
    note(step="play_test_saved", view_before=before, view_after=view, saved=saved)
    shc.menue()
    note(step="main_menu", state=shc.zustand())
    return 0 if saved else 1


if __name__ == "__main__":
    sys.exit(main(*sys.argv[1:]))
