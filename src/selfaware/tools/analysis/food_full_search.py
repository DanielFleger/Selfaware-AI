# -*- coding: utf-8 -*-
"""Search the best full food plan in the model: granary position, 10 apple farms (position and build tick) (#367).

Daniel 29.11.2026 22:12: "wir reden hier wirklich vom maximal besten plan möglich mit allem einberechnet also auch keep und markt und
haus und kornspeicher und alle plantagen etc".

What each building does in the model (food_model.py, rules from the original):
- keep: fixed by the map at (175,345); workers walk from there to their farm. Its buildings (keep, fire, stockpile...) are kept free
  by the exclusion box KEEP_BOX (from the lagebild of 29.11.2026: types 10/41/55/71/72/73 between x 175..186, y 345..353).
- granary: free position; its entry (granary + GRANARY_ENTRY_OFFSET) is where every apple goes.
- market: only sells (the run harness sells above 100); not on any path of the model, so it only has to fit somewhere.
- hovel: the keep houses 10 (measured), 10 farms need 10 workers - a hovel adds no worker in the model and is not built.
Score = mean of the model over the walk/pick settings that fit all 11 game runs (food_series.SETTINGS); blocking by walking
farmers is NOT in the score (the blocking model failed its check on 29.11.2026 22:2x), the run harness retries instead.

Call: PYTHONPATH=src python -m selfaware.tools.analysis.food_full_search <folder> [generations] [seed]
"""

import io
import json
import os
import random
import sys

from selfaware.tools.analysis import food_model as M

# refit 29.11.2026 22:4x on all 13 game runs: walk 16 (measured) / pick 110, walk 17 / pick 100 (sum of errors 141 / 180)
SETTINGS = ((16, 110), (17, 100))

FARM, GRANARY_SIZE, MARKET_SIZE, HOVEL_SIZE = (
    10,
    4,
    5,
    4,
)  # hovel mapper 54 size 4 (food_costs_probe)
KEEP_BOX = (
    174,
    344,
    189,
    358,
)  # x0, y0, x1 (excl.), y1 (excl.): keep buildings at x 175..185, y 345..353 plus 1-4 tiles
LATEST = (
    2 * M.CYCLE
)  # time: build ticks searched in the first two tree cycles (TreeStageLevels[15])
POP, CHILDREN = 24, 48
# Stop after this many generations without a better plan. Set by me: on 29.11.2026 three searches of 150 generations reached
# their final value at generation 65 / 69 / 86 and never improved after (Daniel 22:52 "8:19 gebraucht").
# time: the three searches took 2:43 and 2:45 each, measured from the file times of suche.jsonl (22:46:03, 22:48:46, 22:51:31)
STALL = 30


def inside_map(x, y, size):
    """Same margins as food_speed_run.farm_spots (measured for the 400 map), for any square size."""
    return all(
        abs(yy - 199) + 6 <= x and x + size - 1 <= 399 - abs(yy - 200) - 7
        for yy in (y, y + size - 1)
    )


def overlap(a, b):
    """Squares (x, y, size) or rectangles (x, y, w, h)."""
    ax, ay, aw, ah = a if len(a) == 4 else (a[0], a[1], a[2], a[2])
    bx, by, bw, bh = b if len(b) == 4 else (b[0], b[1], b[2], b[2])
    return ax < bx + bw and bx < ax + aw and ay < by + bh and by < ay + ah


def valid(plan):
    gx, gy = plan["granary"]
    mx, my = plan["market"]
    boxes = [(gx, gy, GRANARY_SIZE), (mx, my, MARKET_SIZE)] + [
        (x, y, FARM) for x, y, _ in plan["farms"]
    ]
    boxes += [(x, y, HOVEL_SIZE) for x, y in plan.get("hovels", [])]
    keep = (KEEP_BOX[0], KEEP_BOX[1], KEEP_BOX[2] - KEEP_BOX[0], KEEP_BOX[3] - KEEP_BOX[1])
    for i, b in enumerate(boxes):
        if not inside_map(*b) or overlap(b, keep):
            return False
        if any(overlap(b, c) for c in boxes[i + 1 :]):
            return False
    # the granary entry (where every apple is put down) and the tile ring around it must be free of every other building;
    # 29.11.2026 22:2x the search put a farm on the entry and scored 636 - in the game no farmer could reach it
    ex, ey = gx + M.GRANARY_ENTRY_OFFSET[0], gy + M.GRANARY_ENTRY_OFFSET[1]
    ring = (ex - 1, ey - 1, 3)
    if overlap(ring, keep) or any(overlap(ring, c) for c in boxes[1:]):
        return False
    if plan.get("markt_huetten_weg"):
        # vorgabe: markt_huetten_weg - market and huts lie farther from the granary entry than every farm
        nah = max(abstand((ex, ey), (x, y, FARM)) for x, y, _ in plan["farms"])
        weg = [(mx, my, MARKET_SIZE)] + [(x, y, HOVEL_SIZE) for x, y in plan.get("hovels", [])]
        if any(abstand((ex, ey), b) <= nah for b in weg):  # vorgabe: markt_huetten_weg
            return False
    return True


def abstand(p, box):
    """Tiles from point p to the nearest tile of the square box (x, y, size), counted like a king's move."""
    x, y, s = box
    return max(x - p[0], 0, p[0] - (x + s - 1), y - p[1], p[1] - (y + s - 1))


def aus_dem_weg(plan):
    """Daniel 19:29/19:36 (vorgabe markt_huetten_weg): start positions for market and huts outside the farms - for each, the first
    free spot on the rings around the granary entry, from just beyond the farthest farm outwards. Returns None if none is valid."""
    p = json.loads(json.dumps(plan))
    p["markt_huetten_weg"] = True
    gx, gy = p["granary"]
    ex, ey = gx + M.GRANARY_ENTRY_OFFSET[0], gy + M.GRANARY_ENTRY_OFFSET[1]
    nah = max(abstand((ex, ey), (x, y, FARM)) for x, y, _ in p["farms"])
    anzahl_huetten = len(p.get("hovels", []))
    p["hovels"] = []  # placed one after the other, so a hut not yet moved does not block the check
    stuecke = [("market", MARKET_SIZE)] + [("hovels", HOVEL_SIZE)] * anzahl_huetten
    for art, s in stuecke:
        if art == "hovels":
            p["hovels"].append(None)
        gefunden = False
        for d in range(
            nah + 1, 400
        ):  # fakt: data/research/struktur_TileMapState.txt (400 map rows, LogicLayer of 80400 tiles)
            for y in range(ey - d - s, ey + d + 1):
                for x in range(ex - d - s, ex + d + 1):
                    if abstand((ex, ey), (x, y, s)) != d:
                        continue
                    if art == "market":
                        p["market"] = [x, y]
                    else:
                        p["hovels"][-1] = [x, y]
                    if valid(p):
                        gefunden = True
                        break
                if gefunden:
                    break
            if gefunden:
                break
        if not gefunden:
            return None
    return p


def two_groups(plan):
    """Daniel 22:09/22:41: the half nearest the granary entry at tick 0, the other half "aussen herum" all at plan["delta"]."""
    gx, gy = plan["granary"]
    entry = (gx + M.GRANARY_ENTRY_OFFSET[0], gy + M.GRANARY_ENTRY_OFFSET[1])
    xy = sorted(
        ((f[0], f[1]) for f in plan["farms"]), key=lambda q: M.dist((q[0] + 5, q[1] + 5), entry)
    )
    half = len(xy) // 2
    return [[x, y, 0] for x, y in xy[:half]] + [[x, y, plan["delta"]] for x, y in xy[half:]]


def score(plan):
    if "delta" in plan:
        plan["farms"] = two_groups(plan)
    farms = [tuple(f) for f in plan["farms"]]
    got = [
        M.simulate_plan(farms, p, walk=w, granary=tuple(plan["granary"]), blocking=False)[0]
        for w, p in SETTINGS
    ]
    return sum(got) / len(got), got


def mutate(plan, r):
    p = json.loads(json.dumps(plan))
    k = r.random()
    if k < 0.2:
        p["granary"] = [p["granary"][0] + r.randint(-6, 6), p["granary"][1] + r.randint(-6, 6)]
    elif k < 0.3:
        # vorgabe: markt_huetten_weg - huts move like the market (same step), one of them chosen at random
        wer = r.randrange(1 + len(p.get("hovels", [])))
        if not wer:
            p["market"] = [p["market"][0] + r.randint(-8, 8), p["market"][1] + r.randint(-8, 8)]
        else:
            h = p["hovels"][wer - 1]
            p["hovels"][wer - 1] = [h[0] + r.randint(-8, 8), h[1] + r.randint(-8, 8)]
    elif k < 0.65:
        i = r.randrange(len(p["farms"]))
        x, y, t = p["farms"][i]
        p["farms"][i] = [x + r.randint(-6, 6), y + r.randint(-6, 6), t]
    elif "delta" in p:
        p["delta"] = min(LATEST, max(0, p["delta"] + int(r.gauss(0, M.CYCLE / 16))))
    else:
        i = r.randrange(len(p["farms"]))
        x, y, t = p["farms"][i]
        p["farms"][i] = [x, y, min(LATEST, max(0, t + int(r.gauss(0, M.CYCLE / 8))))]
    return p


def search(seeds, generations=150, seed=1, journal=None):
    r = random.Random(seed)
    pop = [(score(p), p) for p in seeds if valid(p)]
    while len(pop) < POP:
        p = mutate(r.choice(seeds), r)
        if valid(p):
            pop.append((score(p), p))
    best_mean, last_better = -1.0, 0
    for g in range(generations):
        kids = []
        while len(kids) < CHILDREN:
            c = mutate(r.choice(pop)[1], r)
            if valid(c):
                kids.append((score(c), c))
        uniq = {}
        for s, p in pop + kids:
            uniq[json.dumps(p, sort_keys=True)] = (s, p)
        pop = sorted(uniq.values(), key=lambda e: -e[0][0])[:POP]
        if journal:
            journal.write(
                json.dumps(
                    {
                        "generation": g + 1,
                        "mean": pop[0][0][0],
                        "settings": pop[0][0][1],
                        "plan": pop[0][1],
                    }
                )
                + "\n"
            )
        if pop[0][0][0] > best_mean:
            best_mean, last_better = pop[0][0][0], g
        elif g - last_better >= STALL:
            break
    return pop


def main(folder, generations="150", seed="1", *seed_files):
    os.makedirs(folder, exist_ok=True)
    seeds = []
    for f in seed_files:
        d = json.load(io.open(f, encoding="utf-8"))
        start = {
            "granary": d.get("granary", [190, 336]),
            "market": d.get("market", [200, 336]),
            "farms": d["farms"],
        }
        if os.environ.get("FOOD_TWO_GROUPS"):  # Daniel's form: 5 near at 0, 5 outside at one delta
            start["delta"] = int(os.environ["FOOD_TWO_GROUPS"])
        if d.get("hovels"):
            start["hovels"] = d["hovels"]
        if os.environ.get(
            "FOOD_MARKT_HUETTEN_WEG"
        ):  # vorgabe: markt_huetten_weg (Daniel 30.11.2026 19:29 / 19:36)
            start = aus_dem_weg(start)
            if start is None:
                print("no free spot for market or a hut outside the farms", flush=True)
                return 2
        seeds.append(start)
    with io.open(os.path.join(folder, "suche.jsonl"), "w", encoding="utf-8") as j:
        pop = search(seeds, int(generations), int(seed), j)
    (s, got), best = pop[0]
    io.open(os.path.join(folder, "best.json"), "w", encoding="utf-8").write(
        json.dumps(dict(best, expected=got))
    )
    print(json.dumps({"mean": s, "settings": got, "plan": best}), flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main(*sys.argv[1:]))
