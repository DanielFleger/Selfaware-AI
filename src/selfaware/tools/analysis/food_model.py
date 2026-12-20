# -*- coding: utf-8 -*-
"""Expected value for a food plan, derived from the game's own logic (#367).

Daniel 29.11.2026 21:11: "einen erwartungswert ... aus dem was wir schon über das spiel WISSEN ... nach den laufwegen ... den
abständen ... und der ingame logik wie z.B: wo der kornspeichereingang ist und wo die bäume stehen und wo sie hinlaufen".

Rules taken from the original (decompile in shc-lexicon/data/research/funktionswissen/eingang):
- UpdateAppleTree 0x004F26C0 (spiel_108.txt:983): an apple tree runs stages 0..5 in a loop; it leaves stage s when its counter
  reaches TreeStageLevels[15][s+1]. The row, read from game memory at 0x00B484BC on 29.11.2026 21:16: 0,500,300,200,1000,40,40.
- placeAppleTree 0x004F3560 (spiel_090.txt:1053): a new tree starts in stage 0 with counter rng1 & 31.
- selectClosestAppleTree 0x004F3610 (spiel_090.txt:1081): ANY living apple tree in stage 3 (also of another farm), axis distance
  below 30 from the farmer; the farmer stands 2 tiles beside it.
- UpdateAppleFarmer 0x00553AE0 (spiel_060.txt:471): from his workplace he takes the closest ripe tree, picks, then the closest ripe
  tree to where he stands, four trees in all; on arrival a tree that is no longer in stage 3 sends him home without apples; after
  four he carries ComputeGoodsProduced(3) = 3 (no skirmish bonus in castle builder, all measured gains were multiples of 3) to the
  granary entry, puts down one apple every 5 ticks (tracker > 4), walks back to his workplace and starts over.
Positions read from the lagebild on 29.11.2026 21:2x: granary (190,336) entry (192,340); a farm at (x,y) has its entry at
(x+1,y+3) and its 8 trees at (x+1+4i, y+1+4j), i,j in 0..2 without (0,0) (apple_trees.json, farm 186/322).

NOT in the code read so far - stated as assumptions, each one a number the model takes from outside:
- WALK: 16 ticks per tile, axis (max) distance. Wissensstand.md:2844 measured 8 x (tempo value + 1) = 16 for a direct
  setDestinationForUnit command; for a farmer it is not measured.
- PICK: ticks for one picking animation; fitted to run A (252) - B, C and D are the check.
- Arrival: peasants 4/8/10 at the month holds 1/2/3 (speed_run.jsonl) -> worker n arrives at 200 * (n + 1); a worker starts when
  both he and his farm exist. Workers walk from the keep (175,345).
"""

STAGES = (
    500,
    300,
    200,
    1000,
    40,
    40,
)  # time: TreeStageLevels[15][1..6], read from memory 0x00B484BC on 29.11.2026 21:16
CYCLE = sum(STAGES)
RIPE_FROM = sum(STAGES[:3])  # time: start of stage 3 = 500 + 300 + 200 ticks of the same table
REACH = 30  # selectClosestAppleTree: _minimumDistance < 30
GRANARY_ENTRY = (192, 340)
KEEP = (175, 345)
WALK = 16  # time: measured 29.11.2026 22:06 - apple farmer Nr. 5 tile by tile 16/16/16/16/16/16/16 ticks
FOOTPRINT = 10  # apple farm 10 x 10 tiles (groesse 10 in every build order)
GRANARY_ENTRY_OFFSET = (
    2,
    4,
)  # granary at (190,336) has its entry at (192,340) (lagebild 29.11.2026); same offset assumed elsewhere
DROP = 5  # time: TAKE_RESOURCE_TO_GRANARY puts one apple down when updateTickTracker > 4
ARRIVAL_STEP = (
    200  # time: derived from people 4/8/10 at month holds 1/2/3 (800 ticks each), speed_run.jsonl
)
END = 19200  # time: two year changes, measured 29.11.2026 20:29 (24 months x 800)
TRACKER0 = 16  # rng1 & 31 at planting, mean of 0..31 (measured values 5..25 for the near plan)


def dist(a, b):
    return max(abs(a[0] - b[0]), abs(a[1] - b[1]))


def ripe(tree, t):
    """Stage 3 at tick t for a tree planted at tick tree['t0'] with counter TRACKER0."""
    age = t - tree["t0"] + TRACKER0
    if age < 0:
        return False
    k = age % CYCLE
    return RIPE_FROM <= k < RIPE_FROM + STAGES[3]


def farm_trees(x, y):
    return [(x + 1 + 4 * i, y + 1 + 4 * j) for j in range(3) for i in range(3) if (i, j) != (0, 0)]


def closest_ripe(trees, pos, t):
    best = None
    for tr in trees:
        if tr["t0"] <= t and ripe(tr, t):
            d = dist(pos, tr["xy"])
            if d < REACH and (best is None or d < best[0]):
                best = (d, tr)
    return best[1] if best else None


def ripe_start(tree, t):
    """First tick >= t at which the tree is in stage 3."""
    first = tree["t0"] + RIPE_FROM - TRACKER0
    if t <= first:
        return first
    k = (t - first) % CYCLE
    return t if k < STAGES[3] else t + CYCLE - k


def next_ripe(trees, pos, t, end):
    """Next tick a tree within reach of pos is ripe (at least t + 1), or end."""
    best = end
    for tr in trees:
        if dist(pos, tr["xy"]) < REACH:
            best = min(best, max(ripe_start(tr, t + 1), t + 1))
    return best


def pos_on_walk(seg, t, walk):
    """Where a farmer walking seg = (t0, a, b) stands at tick t: one tile per `walk` ticks, both axes at once until one is done
    (axis distance, as dist). The real path finder is not modelled."""
    t0, a, b = seg
    k = max(0, (t - t0) // walk)
    dx, dy = b[0] - a[0], b[1] - a[1]
    sx, sy = (dx > 0) - (dx < 0), (dy > 0) - (dy < 0)
    return (a[0] + sx * min(k, abs(dx)), a[1] + sy * min(k, abs(dy)))


def on_footprint(p, xy, size=FOOTPRINT):
    return xy[0] <= p[0] < xy[0] + size and xy[1] <= p[1] < xy[1] + size


def run_farmers(farms, pick, walk, end, granary_entry, built, arrivals=None, deliveries=None):
    """One pass: farms [(x, y, planned)], built[n] = the tick farm n really stands. Returns food and every walk segment."""
    trees = [
        {"xy": xy, "t0": built[n]} for n, (x, y, _) in enumerate(farms) for xy in farm_trees(x, y)
    ]
    food = 0
    segs = []

    def go(t, a, b):
        segs.append((t, a, b))
        return t + dist(a, b) * walk

    for n, (x, y, _) in enumerate(farms):
        home = (x + 1, y + 3)
        arrive = arrivals[n] if arrivals else ARRIVAL_STEP * (n + 1)
        t = go(max(arrive, built[n]), KEEP, home)
        pos = home
        while t < end:
            got = 0
            tree = closest_ripe(trees, pos, t)
            if tree is None:
                t = next_ripe(trees, pos, t, end)
                continue
            while got < 4:
                t = go(t, pos, tree["xy"])
                pos = tree["xy"]
                if not ripe(tree, t):
                    break
                t += pick
                got += 1
                if got < 4:
                    tree = closest_ripe(trees, pos, t)
                    if tree is None:
                        break
            if got == 4:
                t = go(t, pos, granary_entry)
                if t + 3 * DROP > end:
                    break
                t += 3 * DROP
                food += 3
                if deliveries is not None:
                    deliveries.append(t)
                pos = granary_entry
            t = go(t, pos, home)
            pos = home
    return food, segs


def first_free(xy, t, segs, walk, end):
    """First tick >= t at which no walking farmer stands on the footprint of a farm at xy (isBuildingPlacementAllowedAtTile)."""
    while t < end:
        busy = [
            s
            for s in segs
            if s[0] <= t < s[0] + dist(s[1], s[2]) * walk
            and on_footprint(pos_on_walk(s, t, walk), xy)
        ]
        if not busy:
            return t
        t += 1
    return end


def simulate_plan(farms, pick, walk=WALK, end=END, granary=(190, 336), blocking=True, rounds=6):
    """Food for a plan with farms [(x, y, planned_tick)] and a granary at `granary`. With blocking, a farm is built at the first
    tick its footprint is free of walking farmers (retry every tick, as food_speed_run retry=1). Returns (food, built ticks)."""
    entry = (granary[0] + GRANARY_ENTRY_OFFSET[0], granary[1] + GRANARY_ENTRY_OFFSET[1])
    built = [t for _, _, t in farms]
    for _ in range(rounds):
        food, segs = run_farmers(farms, pick, walk, end, entry, built)
        if not blocking:
            return food, built
        new = [first_free((x, y), t, segs, walk, end) for x, y, t in farms]
        if new == built:
            return food, built
        built = new
    food, _ = run_farmers(farms, pick, walk, end, entry, built)
    return food, built


def simulate(farms, pick, walk=WALK, end=END):
    """farms: list of (x, y, build_tick) in build order; worker n belongs to farm n. Returns apples delivered (finalFoodProduced)."""
    trees = [{"xy": xy, "t0": t0} for x, y, t0 in farms for xy in farm_trees(x, y)]
    food = 0
    for n, (x, y, t0) in enumerate(farms):
        home = (x + 1, y + 3)
        t = max(ARRIVAL_STEP * (n + 1), t0) + dist(KEEP, home) * walk
        pos = home
        while t < end:
            got = 0
            tree = closest_ripe(trees, pos, t)
            if tree is None:
                # WAITING_1 -> WAITING_0 looks again every tick; nothing changes until the next tree in reach turns ripe,
                # so jump there (same result as stepping tick by tick, checked in tests/test_food_model.py)
                t = next_ripe(trees, pos, t, end)
                continue
            while got < 4:
                t += dist(pos, tree["xy"]) * walk
                pos = tree["xy"]
                if not ripe(tree, t):  # arrived, no longer stage 3 -> home without apples
                    break
                t += pick
                got += 1
                if got < 4:
                    tree = closest_ripe(trees, pos, t)
                    if tree is None:
                        break
            if got == 4:
                t += dist(pos, GRANARY_ENTRY) * walk
                if t + 3 * DROP > end:
                    break
                t += 3 * DROP
                food += 3
                pos = GRANARY_ENTRY
            t += dist(pos, home) * walk
            pos = home
    return food
