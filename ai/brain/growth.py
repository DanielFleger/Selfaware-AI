"""SamurAI's first brain: the phase "grow" of the strategy eco.growth_first (ai/catalog/strategies.json).

It looks at what the eye shows for her place and names the next building, or nothing. It is a small stand-in written by
hand, so that the hands have something to do and Daniel can watch her play (Daniel 22.12.2026: "erste haende dann schon
ein kleiner test im spiel"). It does not learn. The mercenary post, the market, the tax and the army are the business
of economy.py and army.py, next to this file.

The order, each step only if the wood is there:
  1. no woodcutter's hut             -> a woodcutter's hut (wood is what everything else is built from)
  2. no granary                      -> a granary (food has nowhere to go without it)
  3. a peasant at the fire is free   -> a workplace for him: an apple farm while there are fewer farms than huts, else a hut
  4. nobody is free, houses are full -> a hovel (more people can come)
  5. otherwise                       -> nothing
A building the map has no place for is passed over: the next one in this order is taken.

"Free" is a peasant at the fire for whom no workplace is open. A new workplace does not get its worker at once (read from
the eye on 23.12.2026 at tick 201 of the first probe match: her hut stood, four peasants sat at the fire, no woodcutter
yet; the reading is not kept in an evidence file). So a workplace without its worker counts as an open job and takes one
peasant off the free ones - otherwise she would build one workplace per view. Other free peasants still get workplaces.

Costs come from the game (ai/hands asks its cost table), never from this file.
"""

WOOD = 1  # source: ai/eye/eye.lua writes ware 1 to 24 as a list; wood is ware 2 (logik.lua goods names), so entry 1
PEASANT = 1  # source: shc-lexicon units.json, type 1 UT_PEASANT "peasants wait at the campground"

HUT, GRANARY, APPLE_FARM, HOVEL = "BT_WOODCUTTERSHUT", "BT_GRANARY", "BT_APPLEFARM", "BT_HOVEL"
WORKER = {
    HUT: 3,
    APPLE_FARM: 13,
}  # source: shc-lexicon units.json, UT_WOODCUTTER 3 and UT_APPLEFARMER 13
CREW = {
    HUT: 1,
    APPLE_FARM: 1,
}  # source: shc-lexicon buildings/woodcutter_hut.json and apple_farm.json, "employees"


def state(view, slot, types):
    """What the brain needs of the eye's view for one place. `types` maps a building's code name to its type number."""
    player = [p for p in view["players"] if p["slot"] == slot][0]
    units = view["units"]
    have = {
        name: view["buildings"].get("%d:%d" % (slot, number), 0) for name, number in types.items()
    }
    workers = {name: units.get("%d:%d" % (slot, WORKER[name]), 0) for name in WORKER}
    return {
        "wood": player["goods"][WOOD],
        "population": player["population"],
        "housing": player["housing"],
        "peasants": units.get("%d:%d" % (slot, PEASANT), 0),
        "open_jobs": sum(max(0, have[name] * CREW[name] - workers[name]) for name in WORKER),
        "have": have,
    }


def free(s):
    """Peasants at the fire for whom no workplace is open."""
    return s["peasants"] - s["open_jobs"]


def wanted(s, blocked=()):
    """The building the order above asks for, without looking at the wood. `blocked` are buildings the map has no place
    for: she passes them over instead of asking for them again and again (probe 3 on 23.12.2026: with no place left for
    an apple farm she stood still, although wood, free peasants and full houses were there)."""
    have = s["have"]
    if have[HUT] == 0 and HUT not in blocked:
        return HUT
    if have[GRANARY] == 0 and GRANARY not in blocked:
        return GRANARY
    if free(s) > 0:
        order = (APPLE_FARM, HUT) if have[APPLE_FARM] < have[HUT] else (HUT, APPLE_FARM)
        for code in order:
            if code not in blocked:
                return code
    if s["population"] >= s["housing"] and HOVEL not in blocked:
        return HOVEL
    return None


def next_build(s, cost, blocked=()):
    """The next building, or None when nothing is wanted or the wood is missing. `cost` maps a code name to its wood."""
    want = wanted(s, blocked)
    if want is None or s["wood"] < cost[want]:
        return None
    return want
