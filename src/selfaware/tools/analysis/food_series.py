# -*- coding: utf-8 -*-
"""Test series for the food scenario with expected values written BEFORE the runs (#367).

Daniel 29.11.2026 21:11: my open doubts are the next tests - "in welcher gruppe, in welchem zeitabstand /oder random" and "was ist
wenn ich nur 2 farmen max habe" - each with an expected value derived from the game logic (food_model.py).

Writes one plan file per test ({"farms": [[x, y, tick], ...]}, read by food_speed_run) and vorhersage.json with the model's value for
both walk settings that fit the four measured runs (16 ticks/tile with pick 100, 20 with pick 50; food_model docstring).

Call: PYTHONPATH=src python -m selfaware.tools.analysis.food_series <folder>
"""

import io
import json
import os
import random
import sys

from selfaware.tools.analysis import food_model as M
from selfaware.tools.experiments import food_speed_run as F

# (walk ticks per tile, pick ticks), neither measured: refit 29.11.2026 21:35 on all 7 game runs (A-D, s1-s3), total error 18 and 27.
# The first fit (21:2x, runs A-D only) was ((16, 100), (20, 50)); reihe/vorhersage.json was written with it.
SETTINGS = ((18, 80), (20, 60))
FIRST_SETTINGS = ((16, 100), (20, 50))
HALF = (
    M.CYCLE // 2
)  # time: half the tree cycle 2080 (TreeStageLevels[15]) - ripe window of one farm fills the other's gap
TENTH = M.CYCLE // 10  # time: the cycle spread evenly over 10 farms


def tests():
    near = F.farm_spots()
    ten = near[:10]
    a, b = near[0], near[1]
    apart = [p for p in near if M.dist(p, a) >= 40][0]
    t = {}
    for k in (
        TENTH // 2,
        TENTH,
        2 * TENTH,
        HALF,
        1600,
    ):  # time: 104/208/416 = fractions of the cycle, 1040 half, 1600 = 2 months
        t["interval_%d" % k] = [(x, y, k * i) for i, (x, y) in enumerate(ten)]
    t["groups_2x5_half"] = [(x, y, HALF * (i % 2)) for i, (x, y) in enumerate(ten)]
    t["groups_5x2_fifth"] = [(x, y, 2 * TENTH * (i % 5)) for i, (x, y) in enumerate(ten)]
    for seed in (1, 2, 3):
        r = random.Random(seed)
        t["random_%d" % seed] = [(x, y, r.randrange(0, M.CYCLE + 1)) for x, y in ten]
    t["one_farm"] = [(a[0], a[1], 0)]
    t["two_adjacent_same"] = [(a[0], a[1], 0), (b[0], b[1], 0)]
    t["two_adjacent_half"] = [(a[0], a[1], 0), (b[0], b[1], HALF)]
    t["two_apart_half"] = [(a[0], a[1], 0), (apart[0], apart[1], HALF)]
    return t


def main(folder):
    os.makedirs(folder, exist_ok=True)
    out = {}
    for name, farms in tests().items():
        io.open(os.path.join(folder, name + ".json"), "w", encoding="utf-8").write(
            json.dumps({"farms": farms})
        )
        out[name] = {
            "farms": len(farms),
            "expected": [M.simulate(farms, p, walk=w) for w, p in SETTINGS],
            "settings": [list(s) for s in SETTINGS],
        }
        print(name, out[name]["expected"], flush=True)
    io.open(os.path.join(folder, "vorhersage.json"), "w", encoding="utf-8").write(
        json.dumps(out, indent=1)
    )
    return 0


if __name__ == "__main__":
    sys.exit(main(*sys.argv[1:]))
