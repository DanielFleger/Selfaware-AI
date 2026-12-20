# -*- coding: utf-8 -*-
"""Food model with the economy: any number of apple farms, paid with apple gold (#367).

Daniel 29.11.2026 23:10 "Ja, Farmzahl frei" (rule 20:43: wood may be bought with gold from sold apples).

Numbers and where they come from:
- start 40 wood, 150 gold, 20 apples (the map "SAI Gruen 10 Farmen", set 29.11.)
- costs measured 29.11. (Wissensstand 13ac): apple farm 3 wood + 15 gold, granary 5 wood, hovel 5 wood, market 0
- prices read from the running game 29.11.2026 23:1x (mapAndTime.buyAndSalesPriceArray, 0x0117CFD4), per 5 goods: wood buy 15,
  apples sell 15 -> 3 gold per apple; cross-checked against run kombiniert/lauf: 400 apples sold = 1065 gold gain + 60 + 75 spent
- the run harness sells at every month hold while the stock is above 100 (Daniel 19:37), getSellResourceAmount steps
- keep houses 10, every hovel 8 (measured); a peasant arrives every 200 ticks while there is room (vclock, Wissensstand 13z,
  gathering rate 10 from popularity 95 on; 4/8/10 people at month holds 1/2/3 measured)
- consumption: people x 3 per tick, one apple per 15000 (Wissensstand 13ac, cross-check 38 against 36 measured)
Gold only arrives at month holds, so a farm that waits for money is built at the first month hold that can pay for it.
"""

from selfaware.tools.analysis import food_model as M

START = {"wood": 40, "gold": 150, "apples": 20}
FARM_COST = (3, 15)  # wood, gold
GRANARY_WOOD, HOVEL_WOOD = 5, 5
WOOD_BATCH, WOOD_BATCH_GOLD = 5, 15
APPLE_GOLD = 3
SELL_ABOVE = 100
KEEP_ROOM, HOVEL_ROOM = 10, 8
ARRIVAL = 200  # time: vclock 2000 per peasant / 10 per tick (Wissensstand 13z), matches 4/8/10 at month holds
MONTH = 800  # time: one calendar month, measured 29.08. and 29.11.
EAT_PER_TICK, EAT_UNIT = 3, 15000


def sell_amount(stock):
    if stock < 5:
        return stock
    return 5 if stock < 50 else 10 if stock < 100 else 20 if stock < 200 else 50


# Start delay of every new farmer. Tried 29.11.2026 23:5x on the runs kombiniert 507, 20 farms 614, 40 farms 768 (the game's first
# harvests come later than food_model gives: food 21 vs 48 at tick 3200). It did NOT hold: the best fit (1600) put the 10-farm
# run at 438 instead of 507. Kept at 0 until the first harvest is measured in the game.
START_DELAY = (
    0  # time: 0 = rules of food_model only; the fit on the three economy runs sets the real value
)


def arrivals(n, hovel_ticks, end=M.END):
    """Tick each of the first n peasants arrives: every ARRIVAL ticks while there is room; with no room the clock waits."""
    out, t = [], 0
    for k in range(1, n + 1):
        t = t + ARRIVAL
        room_from = (
            0
            if k <= KEEP_ROOM
            else (
                hovel_ticks[(k - KEEP_ROOM - 1) // HOVEL_ROOM]
                if (k - KEEP_ROOM - 1) // HOVEL_ROOM < len(hovel_ticks)
                else end
            )
        )
        t = max(t, room_from)
        out.append(t + START_DELAY)
    return out


def economy(farms, desired, deliveries, end=M.END):
    """Walk the months: deliveries in, eating out, sales at holds, builds when they can be paid. Returns build ticks of the farms,
    hovel ticks and a log of the months."""
    # measured 29.11.2026 (ucp3.log STATUS, run kombiniert/lauf): granary + 5 farms ordered at tick 0 -> holz 40, gold 75 at tick
    # 800; 5 farms at tick 1036 -> holz 25 at 1600. Builds at tick 0 (before the start goods are paid out) cost gold, not wood.
    wood, gold, apples = START["wood"], START["gold"], START["apples"]
    eat_acc = 0
    built, hovels = [None] * len(farms), []
    deliveries = sorted(deliveries)
    d = 0
    log = []
    people_at = None

    def try_build(i, t):
        nonlocal wood, gold
        need_hovel = i >= KEEP_ROOM + HOVEL_ROOM * len(hovels)
        w = 0 if t == 0 else FARM_COST[0] + (HOVEL_WOOD if need_hovel else 0)
        buy = max(0, -(-(w - wood) // WOOD_BATCH)) if w > wood else 0
        g = FARM_COST[1] + buy * WOOD_BATCH_GOLD
        if gold < g:
            return False
        gold -= g
        wood += buy * WOOD_BATCH - w
        if need_hovel:
            hovels.append(t)
        built[i] = t
        return True

    holds = sorted(set([0] + list(range(MONTH, end + 1, MONTH)) + [t for t in desired if t < end]))
    for t in holds:
        while d < len(deliveries) and deliveries[d] <= t:
            apples += 3
            d += 1
        if people_at:
            people = sum(1 for a in people_at if a <= t)
            eat_acc += people * EAT_PER_TICK * (t - log[-1]["tick"] if log else t)
            while eat_acc >= EAT_UNIT and apples > 0:
                apples -= 1
                eat_acc -= EAT_UNIT
        if t % MONTH == 0 and t > 0:
            while apples > SELL_ABOVE:
                n = sell_amount(apples)
                apples -= n
                gold += n * APPLE_GOLD
        for i in range(
            len(farms)
        ):  # in plan order: a later farm never jumps an earlier one that waits
            if built[i] is None:
                if desired[i] <= t and try_build(i, t):
                    continue
                if desired[i] <= t:
                    break
        people_at = arrivals(len(farms), hovels, end)
        log.append(
            {
                "tick": t,
                "gold": gold,
                "wood": wood,
                "apples": apples,
                "farms": sum(b is not None for b in built),
            }
        )
    return built, hovels, log


def simulate(plan, pick, walk=M.WALK, end=M.END, rounds=8):
    """plan: {"granary": [x, y], "farms": [[x, y, desired], ...]} in build order. Returns food, build ticks, hovel ticks, log."""
    g = tuple(plan["granary"])
    entry = (g[0] + M.GRANARY_ENTRY_OFFSET[0], g[1] + M.GRANARY_ENTRY_OFFSET[1])
    farms = [tuple(f) for f in plan["farms"]]
    desired = [f[2] for f in farms]
    built = list(desired)
    hovels = []
    food, log = 0, []
    for _ in range(rounds):
        ready = [b if b is not None else end for b in built]
        # in the game the next free peasant takes the next farm that is built, so peasants go by build order, not plan order
        order = sorted(range(len(farms)), key=lambda i: (ready[i], i))
        by_rank = arrivals(len(farms), hovels, end)
        arr = [0] * len(farms)
        for rank, i in enumerate(order):
            arr[i] = by_rank[rank]
        dl = []
        food, _ = M.run_farmers(farms, pick, walk, end, entry, ready, arrivals=arr, deliveries=dl)
        new, new_h, log = economy(farms, desired, dl, end)
        if new == built and new_h == hovels:
            break
        built, hovels = new, new_h
    return food, built, hovels, log


# ---------------------------------------------------------------------------------------------------------------------------------
# Takt-Bauer (#367, docs/plans/Plan_Takt_Bauer.md, Daniel 30.11.2026 18:04 "bitte so bauen", 18:11 "Ja, in den Kern"): the same rules
# as crates/samurai-kern/src/bauen.rs, decided every tick, so the expectation fits a run with the Kern.
TAKT_COSTS = {
    "farm": FARM_COST,
    "huette": (HOVEL_WOOD, 0),
    "granary": (GRANARY_WOOD, 0),
    "market": (0, 0),
}
RESERVE_TICKS = (
    400  # time: two weeks of 200 ticks (Wissensstand.md:2800, measured) - bauen.rs RESERVE_TAKTE
)
ARRIVAL_FASTEST = 200  # time: one peasant per 2000 / 10 per tick (Wissensstand 13z, measured 02.11.) - bauen.rs ZUZUG_TAKTE


def reserve(people, room):
    """bauen.rs reserve(): apples eaten in the next RESERVE_TICKS ticks by the people there and those who can still arrive."""
    soon = min(people + RESERVE_TICKS // ARRIVAL_FASTEST, max(room, people))
    return -(-soon * EAT_PER_TICK * RESERVE_TICKS // EAT_UNIT)


def economy_takt(reihe, deliveries, end=M.END):
    """reihe [[kind, x, y, ab], ...] in plan order. Every tick like the Kern: entries in order, each in the first tick it can be paid
    (wood bought with gold on the tick before, a command runs on the next tick), sales down to the two-week reserve, peasants every
    ARRIVAL ticks while there is room (keep 10, every hut 8). Entries with ab 0 go at tick 0 for gold only (measured 29.11.).
    Returns the tick each entry stands (None = never), the hut ticks and a monthly log."""
    wood, gold, apples = START["wood"], START["gold"], START["apples"]
    ready = [None] * len(reihe)
    huts_at_start = []
    for i, (kind, _, _, ab) in enumerate(reihe):
        if ab == 0 and gold >= TAKT_COSTS[kind][1]:
            gold -= TAKT_COSTS[kind][1]
            ready[i] = 1  # sent while held at tick 0, runs on tick 1
            if kind == "huette":
                huts_at_start.append(1)
    deliveries = sorted(deliveries)
    d, eat_acc, people, room = 0, 0, 0, KEEP_ROOM
    next_arrival = ARRIVAL
    gold_next, wood_next = 0, 0  # sales and buys land one tick later
    huts, log = list(huts_at_start), []
    first_open = 0
    for t in range(1, end + 1):
        gold += gold_next
        wood += wood_next
        gold_next = wood_next = 0
        while d < len(deliveries) and deliveries[d] <= t:
            apples += 3
            d += 1
        room = KEEP_ROOM + HOVEL_ROOM * sum(
            1
            for i, e in enumerate(reihe)
            if e[0] == "huette" and ready[i] is not None and ready[i] <= t
        )
        if people < room and t >= next_arrival:
            people += 1
            next_arrival = t + ARRIVAL
        elif people >= room:
            next_arrival = max(
                next_arrival, t
            )  # the clock stands full: the next one comes the tick a place is free
        eat_acc += people * EAT_PER_TICK
        while eat_acc >= EAT_UNIT and apples > 0:
            apples -= 1
            eat_acc -= EAT_UNIT
        market = any(
            e[0] == "market" and ready[i] is not None and ready[i] <= t for i, e in enumerate(reihe)
        )
        while first_open < len(reihe) and ready[first_open] is not None:
            first_open += 1
        for i in range(first_open, len(reihe)):
            if ready[i] is not None:
                continue
            kind, _, _, ab = reihe[i]
            kw, kg = TAKT_COSTS[kind]
            if t < ab or gold < kg:
                break
            missing = kw - wood
            if missing > 0:
                clicks = -(-missing // WOOD_BATCH)
                if not market or gold - kg < clicks * WOOD_BATCH_GOLD:
                    break
                gold -= clicks * WOOD_BATCH_GOLD
                wood_next += clicks * WOOD_BATCH
                break
            wood -= kw
            gold -= kg
            ready[i] = t + 1
            if kind == "huette":
                huts.append(t + 1)
        if market:
            n = sell_amount(apples)
            if n > 0 and apples - n >= reserve(people, room):
                apples -= n
                gold_next += n * APPLE_GOLD
        if t % MONTH == 0:
            log.append(
                {
                    "tick": t,
                    "gold": gold,
                    "wood": wood,
                    "apples": apples,
                    "people": people,
                    "built": sum(r is not None for r in ready),
                }
            )
    return ready, huts, log


def simulate_takt(plan, pick, walk=M.WALK, end=M.END, rounds=8):
    """plan: {"granary": [x, y], "reihe": [[kind, x, y, ab], ...]}. Farm build ticks and hut ticks from economy_takt, harvest from
    food_model.run_farmers; repeated until both stop changing (like simulate). Returns food, ready ticks, hut ticks, log."""
    g = tuple(plan["granary"])
    entry = (g[0] + M.GRANARY_ENTRY_OFFSET[0], g[1] + M.GRANARY_ENTRY_OFFSET[1])
    reihe = [list(e) for e in plan["reihe"]]
    farm_idx = [i for i, e in enumerate(reihe) if e[0] == "farm"]
    farms = [(reihe[i][1], reihe[i][2], reihe[i][3]) for i in farm_idx]
    dl, food, ready, huts, log = [], 0, None, [], []
    for _ in range(rounds):
        new_ready, new_huts, log = economy_takt(reihe, dl, end)
        if new_ready == ready and new_huts == huts:
            break
        ready, huts = new_ready, new_huts
        built = [ready[i] if ready[i] is not None else end for i in farm_idx]
        order = sorted(range(len(farms)), key=lambda k: (built[k], k))
        by_rank = arrivals(len(farms), huts, end)
        arr = [0] * len(farms)
        for rank, k in enumerate(order):
            arr[k] = by_rank[rank]
        dl = []
        food, _ = M.run_farmers(farms, pick, walk, end, entry, built, arrivals=arr, deliveries=dl)
    return food, ready, huts, log
