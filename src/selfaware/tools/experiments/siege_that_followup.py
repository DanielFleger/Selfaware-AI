# -*- coding: utf-8 -*-
"""Lauf 4 follow-up (#367). Daniel 29.11.2026 17:24 "Ja nachprobe". The game is already in Siege That (siege_that_probe).

The budget is set the way button Nr 4 would set it (startResources[4] = 1000 stone, [15] = 1500 gold, rest_068.txt), Kern 180
(ledger without units) is loaded, then: 4 wall tiles (per tile height, budget before/after), one brazier (command 69, ET_BRAZIER
14: gold and budget before/after), one wall tile erased (budget +1 expected). The ledger file is copied only if it was written
in this run (its tick must be this game's tick).

Call: SHC_INSTANZ=team-liga PYTHONPATH=src python -m selfaware.tools.experiments.siege_that_followup <folder>
"""

import io
import json
import os
import shutil
import sys

from selfaware.game.ucp import shc
from selfaware.tools.experiments import eraser_proof as P
from selfaware.tools.experiments import siege_that_probe as S
from selfaware.tools.experiments import wall_rows_castle_builder as W

WALL_AT = (220, 200)


def main(folder):
    os.makedirs(folder, exist_ok=True)
    journal = os.path.join(folder, "followup.jsonl")

    def note(**k):
        io.open(journal, "a", encoding="utf-8").write(json.dumps(k, ensure_ascii=False) + "\n")
        print(json.dumps(k, ensure_ascii=False)[:300], flush=True)

    shc.senden([{"pause": True}], 2.0)
    answer = shc.senden([{"kern": {"laden": "samurai_kern_180.dll"}}], 3.0, bis="KERN")
    note(step="kern_loaded", answer=[z for z in answer if "KERN" in z][-2:])
    shc.senden([{"poke": S.STONE_LEFT, "wert": 1000}, {"poke": S.GOLD_LEFT, "wert": 1500}], 1.0)
    W.run_ticks(3)
    note(step="budget_set", **S.read())
    cells = [(WALL_AT[0] + i, WALL_AT[1]) for i in range(4)]
    b = S.read()
    W.command(S.SP, 25, [WALL_AT[0], WALL_AT[1], WALL_AT[0] + 3, WALL_AT[1], 25, 4])
    W.run_ticks(10)
    a = S.read()
    note(
        step="wall_4_tiles",
        tiles=[P.tile_state(W.tile(x, y)) for x, y in cells],
        before=b,
        after=a,
        budget_stone_used=b["start_stone"] - a["start_stone"],
    )
    b = S.read()
    W.command(S.SP, 69, [S.SP, 230 * 8, 200 * 8, 8, 14, 1])
    W.run_ticks(5)
    a = S.read()
    note(
        step="brazier",
        before=b,
        after=a,
        gold_used=b["gold"] - a["gold"],
        budget_gold_used=b["start_gold"] - a["start_gold"],
    )
    b = S.read()
    W.command(S.SP, 41, [W.tile(*cells[0]), 100])
    W.run_ticks(5)
    a = S.read()
    note(step="erase_wall_tile", tile_after=P.tile_state(W.tile(*cells[0])), before=b, after=a)
    tick_now = shc.zustand().get("tick")
    W.run_ticks(110)
    goods = os.path.join(W.B.SPIEL, "ucp", "villagestudio", "kern_goods.txt")
    text = io.open(goods, encoding="utf-8").read() if os.path.exists(goods) else ""
    ticks = [int(t.split("=")[1]) for t in text.split() if t.startswith("tick=")]
    fresh = bool(ticks) and max(ticks) >= tick_now
    note(
        step="ledger",
        written_this_run=fresh,
        ledger_tick=max(ticks) if ticks else None,
        game_tick=tick_now,
    )
    if fresh:
        shutil.copy2(goods, os.path.join(folder, "kern_goods.txt"))
    return 0


if __name__ == "__main__":
    sys.exit(main(*sys.argv[1:]))
