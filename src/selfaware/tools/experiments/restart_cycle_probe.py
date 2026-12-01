# -*- coding: utf-8 -*-
"""Step 0 of docs/plans/Plan_Nahrung_Stufe1.md (#367): how long does one restart of the food scenario take?
Daniel 29.11.2026 20:55 "Ja, beide laufen".

One cycle = shc.castle_builder_start(row): main menu -> castle builder map choice -> start -> held before the first tick.
Measured per cycle: wall time, the held state (view, pause, tick), and the start goods after the hold. Three cycles, so a slow
first load (files not cached yet) shows up as the odd one out.

Call: SHC_INSTANZ=team-liga PYTHONPATH=src python -m selfaware.tools.experiments.restart_cycle_probe <folder> [row] [cycles]
"""

import io
import json
import os
import sys
import time

from selfaware.game.ucp import shc


def main(folder, row="7", cycles="3"):
    os.makedirs(folder, exist_ok=True)
    journal = os.path.join(folder, "restart_cycles.jsonl")
    walls = []
    for n in range(int(cycles)):
        t0 = time.time()
        state = shc.castle_builder_start(int(row))
        wall = round(time.time() - t0, 2)
        walls.append(wall)
        line = {
            "cycle": n + 1,
            "wall_s": wall,
            "view": state.get("ansicht"),
            "pause": state.get("pause"),
            "tick": state.get("tick"),
            "time": time.strftime("%H:%M:%S"),
        }
        io.open(journal, "a", encoding="utf-8").write(json.dumps(line, ensure_ascii=False) + "\n")
        print(json.dumps(line, ensure_ascii=False), flush=True)
    print(json.dumps({"cycles": len(walls), "wall_s": walls, "max_s": max(walls)}), flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main(*sys.argv[1:]))
