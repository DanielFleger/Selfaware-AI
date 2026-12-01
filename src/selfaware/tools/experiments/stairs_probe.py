# -*- coding: utf-8 -*-
"""Stairs probe (#367). Daniel 29.11.2026 17:08 "Ja, Treppen" (list point 4).

Question: how many stair tiles does the wall command place, how high is each, what do they cost? Known so far: a row of 50
stairs beside a 50-tile wall cost 10 quarters (16:13 run), 10 stairs on free ground placed nothing (16:26 proof).
Expectation from placeWalls (0x0041C190 counts stair as high): 2 quarters per placed stair tile.

On the castle builder test map: stone filled to 60 as start goods; a wall row of 10 tiles; then 10 stairs in a row directly
beside it (parallel); then 6 stairs going away from the wall on the other side (perpendicular). After every build: per tile
height above ground and building layer, and the quarters charged = 4 x stone paid - partialStoneCounter before + after.

Call: SHC_INSTANZ=team-liga PYTHONPATH=src python -m selfaware.tools.experiments.stairs_probe <folder> [player]
"""

import io
import json
import os
import sys

from selfaware.game.ucp import shc
from selfaware.tools.experiments import eraser_proof as P
from selfaware.tools.experiments import market_probe as M
from selfaware.tools.experiments import wall_rows_castle_builder as W

WALL_Y, X0, LENGTH = 160, 130, 10
BUILDS = [
    ("wall", 25, (X0, WALL_Y, X0 + LENGTH - 1, WALL_Y), LENGTH),
    ("stairs_parallel", 27, (X0, WALL_Y + 1, X0 + LENGTH - 1, WALL_Y + 1), LENGTH),
    ("stairs_away", 27, (X0 + 5, WALL_Y - 1, X0 + 5, WALL_Y - 6), 6),
]


def charged_quarters(before, after):
    """Quarters a wall build took: whole stones paid x 4, minus the remainder it used, plus the remainder it left."""
    return 4 * (before["stone"] - after["stone"]) - before["partial_stone"] + after["partial_stone"]


def tiles(x0, y0, x1, y1):
    if y0 == y1:
        return [(x, y0) for x in range(min(x0, x1), max(x0, x1) + 1)]
    step = 1 if y1 >= y0 else -1
    return [(x0, y) for y in range(y0, y1 + step, step)]


def main(folder, sp="1"):
    sp = int(sp)
    os.makedirs(folder, exist_ok=True)
    journal = os.path.join(folder, "stairs.jsonl")

    def note(**k):
        io.open(journal, "a", encoding="utf-8").write(json.dumps(k, ensure_ascii=False) + "\n")
        print(json.dumps(k, ensure_ascii=False)[:300], flush=True)

    shc.senden([{"pause": True}], 2.0)
    if not M.fill(sp, W.STONE, 60, note):
        return 1
    for name, mapper, (x0, y0, x1, y1), n in BUILDS:
        cells = tiles(x0, y0, x1, y1)
        empty = [P.tile_state(W.tile(x, y)) for x, y in cells]
        before = W.values(sp)
        W.command(sp, 25, [x0, y0, x1, y1, mapper, n])
        W.run_ticks(15)
        after = W.values(sp)
        state = [P.tile_state(W.tile(x, y)) for x, y in cells]
        placed = sum(1 for s in state if s["height"] > 0)
        note(
            step=name,
            mapper=mapper,
            tiles=cells,
            before_tiles=empty,
            after_tiles=state,
            placed=placed,
            charged_quarters=charged_quarters(before, after),
            expected_quarters_if_high=2 * placed,
            before=before,
            after=after,
        )
    return 0


if __name__ == "__main__":
    sys.exit(main(*sys.argv[1:]))
