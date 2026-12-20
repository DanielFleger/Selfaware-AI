# -*- coding: utf-8 -*-
"""Measure the first harvest of the food scenario tick by tick (#367).

Daniel 29.11.2026 23:50 "Ja, messen". The model delivers the first apples at tick 1519, the game had food 0 at 1600 and 12 at 2400
(run kombiniert/lauf, 22:58). This probe plays the same plan up to tick 4000 and holds every HOLD ticks; at each hold it writes the
food counter, every apple tree (stage, stageTracker, farm) and every unit of player 1 (type, place, state, load, workplace).

Call: SHC_INSTANZ=team-liga PYTHONPATH=src python -m selfaware.tools.experiments.first_harvest_probe <folder> <plan.json> [row]
"""

import io
import json
import os
import sys
import time

from selfaware.game.ucp import shc
from selfaware.game.ucp.drehwert import drehwert
from selfaware.tools.experiments import food_speed_run as F
from selfaware.tools.experiments import wall_rows_castle_builder as W
from selfaware.tools.experiments.apple_tree_probe import trees

HOLD = 40  # time: the shortest apple tree stage (TreeStageLevels[15] = 500/300/200/1000/40/40, read 0x00B484BC 21:16)
UNTIL = 4000  # time: the game had food 21 at tick 3200 against the model's 48 - the gap opens before 4000 (run 22:58)


def main(folder, plan_file, row="7"):
    os.makedirs(folder, exist_ok=True)
    out = io.open(os.path.join(folder, "erste_ernte.jsonl"), "a", encoding="utf-8")

    def note(**k):
        k["time"] = time.strftime("%H:%M:%S")
        out.write(json.dumps(k, ensure_ascii=False) + "\n")
        out.flush()

    note(step="start", state=shc.castle_builder_start(int(row)))
    note(step="tempo", answer=shc.tempo_setzen(F.TEMPO_TOP))
    granary, market = F.stores(plan_file)
    pending = F.schedule(plan_file)

    def build(mapper, at, size):
        soll = drehwert(mapper)  # B-144
        shc.senden(
            [
                {
                    "player": F.SP,
                    "baue": {
                        "mapper": mapper,
                        "x": at[0],
                        "y": at[1],
                        "groesse": size,
                        "richtung": soll,
                    },
                }
            ],
            2.0,
        )  # time: cap only, returns on the receipt

    for _, mapper, at, size in (granary, market):
        build(mapper, at, size)
    tick = 0
    while tick < UNTIL:
        for t, xy in [e for e in pending if e[0] <= tick]:
            build(F.FARM, xy, 10)
            note(step="build", at=xy, planned=t, tick=tick)
        pending = [e for e in pending if e[0] > tick]
        nxt = min([tick + HOLD] + [t for t, _ in pending if t > tick])
        shc.senden([{"tickpause": {"bei": nxt}}], 2.0)  # time: cap only, returns on the receipt
        size = os.path.getsize(W.B.LOG)
        shc.senden([{"pause": False}], 2.0)  # time: cap only, returns on the receipt
        F.wait_for_hold(size)
        tick = shc.zustand()["tick"]
        food = shc.lesen([(F.FOOD_PRODUCED, 1)])[F.FOOD_PRODUCED][0]
        W.buildings(F.SP)  # also writes lagebild.txt (units)
        units = [u for u in F.lagebild_units() if u.get("besitzer") == F.SP]
        tr = [
            {k: t[k] for k in ("i", "x", "y", "stage", "stageTracker", "farm")}
            for t in trees()
            if t["type"] == trees_type()
        ]
        note(
            step="hold",
            tick=tick,
            food=food,
            units=[
                {k: u.get(k) for k in ("nr", "typ", "x", "y", "zustand", "ladung", "arbeitsplatz")}
                for u in units
            ],
            trees=tr,
        )
    shc.senden(
        [{"tickpause": "aus"}, {"pause": True}], 2.0
    )  # time: cap only, returns on the receipt
    note(step="end", tick=tick)
    return 0


def trees_type():
    """The apple tree type as the trees of a farm carry it (apple_trees.json, 29.11.2026: every new tree of a farm)."""
    d = json.load(
        io.open(
            os.path.join(
                os.path.dirname(__file__),
                "..",
                "..",
                "..",
                "..",
                "data",
                "research",
                "auge_apfelbaum_20261129",
                "apple_trees.json",
            ),
            encoding="utf-8",
        )
    )
    return d["trees"][0]["type"]


if __name__ == "__main__":
    sys.exit(main(*sys.argv[1:]))
