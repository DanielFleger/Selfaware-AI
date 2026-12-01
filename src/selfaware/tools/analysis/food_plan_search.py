# -*- coding: utf-8 -*-
"""Search the food model for the best farm plan, then hand the top plans to the game (#367).

Daniel 29.11.2026 21:23: "ja, so machen das wäre viel schneller und dann testen wir einfach nur die vielversprechendsten" - the
model (food_model.py, rules from the original) stands in for the game; only the best plans are played in the game afterwards.

Plan = up to 10 farms, each a grid spot (farm_spots of food_speed_run, the nearest CANDIDATES to the granary, 12 tiles apart so
they never overlap) and a build tick. Score = mean of the model over both walk settings that fit the measured runs
(food_series.SETTINGS), so a plan only wins if it wins under both. Search: an evolution with a fixed seed - keep the best, mutate
one farm's tick or swap one spot; the journal holds the best plan of every generation.

Call: PYTHONPATH=src python -m selfaware.tools.analysis.food_plan_search <folder> [generations] [seed]
"""

import io
import json
import os
import random
import sys

from selfaware.tools.analysis import food_model as M
from selfaware.tools.analysis.food_series import SETTINGS
from selfaware.tools.experiments import food_speed_run as F

CANDIDATES = 30  # nearest grid spots offered to the search (the near plan used the nearest 10)
FARMS = 10  # Daniel 19:4x: up to 10 apple farms
LATEST = (
    2 * M.CYCLE
)  # time: build ticks searched in the first two tree cycles (2 x 2080, TreeStageLevels[15])
POP, CHILDREN = 20, 40
TOP = 3  # Daniel 21:23 "die vielversprechendsten" - 3 as proposed at 21:22


def score(plan, spots):
    farms = [(spots[i][0], spots[i][1], t) for i, t in plan]
    got = [M.simulate(farms, p, walk=w) for w, p in SETTINGS]
    return sum(got) / len(got), got


def random_plan(r):
    idx = r.sample(range(CANDIDATES), FARMS)
    return sorted((i, r.randrange(0, LATEST + 1)) for i in idx)


def mutate(plan, r):
    plan = list(plan)
    k = r.randrange(len(plan))
    i, t = plan[k]
    if r.random() < 0.5:
        t = min(LATEST, max(0, t + int(r.gauss(0, M.CYCLE / 8))))
    else:
        free = [c for c in range(CANDIDATES) if c not in {p[0] for p in plan}]
        i = r.choice(free)
    plan[k] = (i, t)
    return sorted(plan)


def search(generations=60, seed=1, journal=None):
    r = random.Random(seed)
    spots = F.farm_spots()[:CANDIDATES]
    pop = []
    for _ in range(POP):
        p = random_plan(r)
        pop.append((score(p, spots), p))
    for g in range(generations):
        kids = [mutate(r.choice(pop)[1], r) for _ in range(CHILDREN)]
        pop += [(score(k, spots), k) for k in kids]
        uniq = {}
        for s, p in pop:
            uniq[tuple(p)] = (s, p)
        pop = sorted(uniq.values(), key=lambda e: -e[0][0])[:POP]
        if journal:
            (s, got), best = pop[0]
            journal.write(
                json.dumps({"generation": g + 1, "mean": s, "settings": got, "plan": best}) + "\n"
            )
    return pop, spots


def main(folder, generations="60", seed="1"):
    os.makedirs(folder, exist_ok=True)
    with io.open(os.path.join(folder, "suche.jsonl"), "w", encoding="utf-8") as j:
        pop, spots = search(int(generations), int(seed), j)
    top = []
    for n, ((s, got), plan) in enumerate(pop[:TOP], 1):
        farms = [[spots[i][0], spots[i][1], t] for i, t in plan]
        io.open(os.path.join(folder, "top%d.json" % n), "w", encoding="utf-8").write(
            json.dumps({"farms": farms})
        )
        top.append({"name": "top%d" % n, "expected_mean": s, "expected": got, "farms": farms})
        print("top%d" % n, s, got, farms, flush=True)
    io.open(os.path.join(folder, "vorhersage.json"), "w", encoding="utf-8").write(
        json.dumps(top, indent=1)
    )
    return 0


if __name__ == "__main__":
    sys.exit(main(*sys.argv[1:]))
