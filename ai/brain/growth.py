"""SamurAI's first brain: the phase "grow" of the strategy eco.growth_first (ai/catalog/strategies.json).

It looks at what the eye shows for her place and names the next building, or nothing (Daniel 22.12.2026: "erste haende
dann schon ein kleiner test im spiel"). The mercenary post, the market, the tax and the army are the business of
economy.py and army.py, next to this file; which workplace a free peasant gets is reckoned in works.py.

The order, each step only if the wood is there:
  1. no woodcutter's hut             -> a woodcutter's hut (wood is what everything else is built from)
  2. no granary                      -> a granary (food has nowhere to go without it)
  3. her houses are full             -> a hovel (people come only while there is room), however many peasants are
                                        free; while the wood for it is missing, step 4
  4. a peasant at the fire is free   -> the workplace her reckoning names for him (`work`, ai/brain/works.py: the
                                        chain whose workers bring most). Nothing while it names none
  5. otherwise                       -> nothing
A building the map has no place for is passed over.

Until 25.12.2026 step 3 was a hut or an apple farm in turn. With that every free peasant became a woodcutter while her
orchards ripened: 12 huts at tick 1500 with 2 wood in her store (team probe 15), up to 64 huts for one tree (the second
checker's P3).

"Free" is a peasant at the fire for whom no workplace is open. A new workplace does not get its worker at once (read from
the eye on 23.12.2026 at tick 201 of the first probe match: her hut stood, four peasants sat at the fire, no woodcutter
yet; the reading is not kept in an evidence file). So a workplace without its worker counts as an open job and takes one
peasant off the free ones - otherwise she would build one workplace per view. Other free peasants still get workplaces.

Costs come from the game (ai/hands asks its cost table), never from this file.
"""

import importlib.util
import os


def _beside(name):
    """A module that lies next to this file. This file is loaded by its path, not as part of a package."""
    path = os.path.join(os.path.dirname(os.path.abspath(__file__)), name + ".py")
    spec = importlib.util.spec_from_file_location("samurai_" + name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


works = _beside("works")

WOOD = 1  # source: ai/eye/eye.lua writes ware 1 to 24 as a list; wood is ware 2 (logik.lua goods names), so entry 1
PEASANT = 1  # source: shc-lexicon units.json, type 1 UT_PEASANT "peasants wait at the campground"

HUT, GRANARY, APPLE_FARM, HOVEL = works.HUT, "BT_GRANARY", works.APPLE_FARM, "BT_HOVEL"


def state(view, slot, types):
    """What the brain needs of the eye's view for one place. `types` maps a building's code name to its type number."""
    player = [p for p in view["players"] if p["slot"] == slot][0]
    units = view["units"]
    have = {
        name: view["buildings"].get("%d:%d" % (slot, number), 0) for name, number in types.items()
    }
    # every kind of unit that works at one of her workplaces: an iron mine has two kinds (works.py, "helper")
    kinds = {
        work[key] for work in works.WORKS.values() for key in ("worker", "helper") if key in work
    } | {work["worker"] for work in works.SERVICES.values()}
    workers = {kind: units.get("%d:%d" % (slot, kind), 0) for kind in kinds}
    return {
        "wood": player["goods"][WOOD],
        "population": player["population"],
        "housing": player["housing"],
        "peasants": units.get("%d:%d" % (slot, PEASANT), 0),
        "open_jobs": works.open_jobs(have, workers),
        "have": have,
    }


def free(s):
    """Peasants at the fire for whom no workplace is open."""
    return s["peasants"] - s["open_jobs"]


def wanted(s, blocked=(), work=None):
    """The building the order above asks for, without looking at the wood. `blocked` are buildings the map has no place
    for: she passes them over instead of asking for them again and again (probe 3 on 23.12.2026: with no place left for
    an apple farm she stood still, although wood, free peasants and full houses were there). `work` is the workplace
    her reckoning names for a free peasant, or None."""
    have = s["have"]
    if have[HUT] == 0 and HUT not in blocked:
        return HUT
    if have[GRANARY] == 0 and GRANARY not in blocked:
        return GRANARY
    idle = free(s)
    full = s["population"] >= s["housing"] and HOVEL not in blocked
    # her houses are full: the hovel first, however many peasants are free - people come only while there is room,
    # and everybody at her fire pays tax and can be recruited.
    # Until 25.12.2026 a hovel came only when nobody was free: with 5 to 10 peasants always at her fire her castle
    # stood at "114 of 114" people for 3000 ticks (team probes 21, 22 and 24). Then for two hours: the hovel first
    # only while fewer than eight were free - and once her books of food named an apple farm for every free
    # peasant, she stood at "42 of 42" from tick 4300 to 7300 with up to 23 of them at her fire (team probe 31)
    if full:
        return HOVEL
    return work if idle > 0 else None


def next_build(s, cost, blocked=(), work=None):
    """The next building, or None when nothing is wanted or the wood is missing. `cost` maps a code name to its wood."""
    want = wanted(s, blocked, work)
    if want == HOVEL and s["wood"] < cost[HOVEL] and work is not None and free(s) > 0:
        # full houses and too little wood for a hovel: the workplace she can pay goes first - with 5 wood, full
        # houses and no gold she built nothing, though an apple farm costs just that (the fifth checker's S10)
        want = work
    if want is None or s["wood"] < cost[want]:
        return None
    return want
