"""SamurAI's first brain: her opening and the phase "grow" of the strategy eco.growth_first
(ai/catalog/strategies.json).

It looks at what the eye shows for her place and names the next building, or nothing (Daniel 22.12.2026: "erste haende
dann schon ein kleiner test im spiel"). The tax, the rations and the army are the business of economy.py and army.py,
next to this file; which workplace a free peasant gets is reckoned in works.py. She asks again after every order she
gives, with that order counted in (ai/run.py), so that all she has the wood for goes out in one go.

The order (Daniel 25.12.2026, his own opening; the plan he approved that evening):
  1. no granary                      -> a granary (food has nowhere to go without it)
  2. no market                       -> a market: from then on her gold buys the wood for the rest
  3. fewer than ROOM_AHEAD places are free in her houses
                                     -> a hovel (people come only while there is room), however many peasants are
                                        free; while the wood for it is missing, step 6
  4. her castle is still small (OPENING_PEOPLE) and lacks something of OPENING
                                     -> four hovels, ten woodcutters' huts, seven apple farms, in this order. The
                                        workplaces stand before their people come: a peasant arrives every 50 ticks at
                                        best, and an apple tree ripens without a farmer (shc-lexicon
                                        tactics_rules.json, seasoning). The farms come as two groups: the first
                                        half at once (FIRST_GROUP), the other half when the trees of the first turn
                                        ripe - whether her castle is still small then or not (ai/run.py, orchard)
  5. no mercenary post               -> a mercenary post (economy.py puts it before step 3 as soon as she has gold for
                                        fighters)
  6. a peasant at the fire is free   -> the workplace her reckoning names for him (`work`, ai/brain/works.py: the
                                        chain whose workers bring most). Nothing while it names none
  7. otherwise                       -> nothing
A building the map has no place for is passed over.

Until 25.12.2026 a hut came first, then the granary, and a workplace only for a peasant who already sat at her fire; the
post came with ten people and the market after it. In Daniel's three matches of that noon that made 1 to 3 huts, 1 to 4
apple farms and one hovel by tick 1000, her houses were full from tick 500 to 560 on, and 1700 to 2000 gold lay unused
until tick 1200 (evidence: DD-Berichte/SAI/belege/2026-12-25_lexikon-armee/eroeffnung_heute.txt, unbenutzt_heute.txt).
Before that a free peasant got a hut or an apple farm in turn: 12 huts at tick 1500 with 2 wood in her store (team probe
15), up to 64 huts for one tree (the second checker's P3).

"Free" is a peasant at the fire for whom no workplace is open. A new workplace does not get its worker at once (read from
the eye on 23.12.2026 at tick 201 of the first probe match: her hut stood, four peasants sat at the fire, no woodcutter
yet; the reading is not kept in an evidence file). So a workplace without its worker counts as an open job and takes one
peasant off the free ones - otherwise she would build one workplace per view. Other free peasants still get workplaces.

Costs come from the game (ai/hands asks its cost table), never from this file.
"""

import importlib.util
import os
import sys


def _beside(name):
    """A module that lies next to this file, loaded once and shared via sys.modules."""
    key = "samurai_" + name
    module = sys.modules.get(key)
    if module is not None:
        return module
    path = os.path.join(os.path.dirname(os.path.abspath(__file__)), name + ".py")
    spec = importlib.util.spec_from_file_location(key, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[key] = module
    try:
        spec.loader.exec_module(module)
    except BaseException:
        if sys.modules.get(key) is module:
            del sys.modules[key]
        raise
    return module


def _facts():
    """Load ai/facts.py once as singleton 'samurai_facts'."""
    module = sys.modules.get("samurai_facts") or sys.modules.get("ai.facts")
    if module is not None:
        sys.modules.setdefault("samurai_facts", module)
        return module
    path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "facts.py")
    spec = importlib.util.spec_from_file_location("samurai_facts", os.path.abspath(path))
    module = importlib.util.module_from_spec(spec)
    sys.modules["samurai_facts"] = module
    try:
        spec.loader.exec_module(module)
    except BaseException:
        if sys.modules.get("samurai_facts") is module:
            del sys.modules["samurai_facts"]
        raise
    return module


_FACTS = _facts()
works = _beside("works")

WOOD = _FACTS.EYE_GOODS_INDEX[
    "WOOD"
]  # source: ai/facts.py EYE_GOODS_INDEX (0-based in eye.json; wood is ware 2)
PEASANT = _FACTS.PEASANT  # source: ai/facts.py, type 1 UT_PEASANT "peasants wait at the campground"

HUT, GRANARY, APPLE_FARM, HOVEL = works.HUT, "BT_GRANARY", works.APPLE_FARM, "BT_HOVEL"
MARKET, POST = (
    "BT_MARKETPLACE",
    "BT_MERCENARYPOST",
)  # VillageStudio/lib/gebaeude.json, "laufzeitName" of the entries with mapper 77 and 86
KEEP_HOLDS = 10  # source: the eye's "housing" before her first hovel, in all six openings of Daniel's matches of
# 25.12.2026 (DD-Berichte/SAI/belege/2026-12-25_eroeffnung/wohnraum_am_anfang.txt)
HOVEL_HOLDS = 8  # source: shc-lexicon buildings/hovel.json, population_provided.game
OPENING = (
    (HOVEL, 4),
    (HUT, 10),
    (APPLE_FARM, 7),
)  # source: Daniel 25.12.2026 - granary, market, houses, then woodcutters (not sparing, a good ten), then apple
# farms. Four hovels and seven farms are what the 100 wood of the start pay for beside that: 5 + 5 + 24 + 30 + 35 = 99
# So many of her opening's farms are her first group; the others are her second, planted when the trees of the first turn
# ripe. From then on one of the two groups always bears, and every farmer picks where the trees are ripe (he takes any ripe
# apple tree within 30 tiles, whoever planted it)
FARMS = dict(OPENING)[APPLE_FARM]
FIRST_GROUP = (FARMS + 1) // 2  # source: Daniel 04.10.2026, seasoning
OPENING_PEOPLE = (
    KEEP_HOLDS + HOVEL_HOLDS * dict(OPENING)[HOVEL]
)  # source: what those houses hold. A castle
# that has outgrown them - one she takes over in the middle of a match - is not measured by the opening
ROOM_AHEAD = 5  # source: the plan Daniel approved on 25.12.2026 - a hovel as soon as fewer than five places are free.
# At her fastest a peasant comes every 50 ticks (processSingleTimeTick 0x0045CA20: the clock starts at 2000 of 4000 and
# gains 40 a tick), so five places last 250 ticks; an order of hers stood after 10 to 200 (auftrag_gegen_liste.txt)


def staff(view, slot, types):
    """(code name -> buildings of hers, unit type -> units of hers who work at one of her workplaces)."""
    units = view["units"]
    have = {
        name: view["buildings"].get("%d:%d" % (slot, number), 0) for name, number in types.items()
    }
    # every kind of unit that works at one of her workplaces: an iron mine has two kinds (works.py, "helper")
    kinds = {
        work[key] for work in works.WORKS.values() for key in ("worker", "helper") if key in work
    } | {work["worker"] for work in works.SERVICES.values()}
    return have, {kind: units.get("%d:%d" % (slot, kind), 0) for kind in kinds}


def waiting(view, slot, types):
    """{code name: how many of her workplaces of this kind wait for a worker} (works.waiting)."""
    return works.waiting(*staff(view, slot, types))


def state(view, slot, types):
    """What the brain needs of the eye's view for one place. `types` maps a building's code name to its type number."""
    player = [p for p in view["players"] if p["slot"] == slot][0]
    units, (have, workers) = view["units"], staff(view, slot, types)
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


def opening(s, blocked=()):
    """The next building of steps 1 to 5 above, without looking at the wood; None when nothing of them is missing.
    `blocked` are buildings the map has no place for: she passes them over instead of asking for them again and again
    (probe 3 on 23.12.2026: with no place left for an apple farm she stood still, although wood, free peasants and full
    houses were there)."""
    have = s["have"]

    def lacks(code, number=1):
        return code not in blocked and have.get(code, 0) < number

    if lacks(GRANARY):
        return GRANARY
    if lacks(MARKET):
        return MARKET
    # little room left: a hovel first, however many peasants are free - people come only while there is room, and
    # everybody at her fire pays tax and can be recruited.
    # Until 25.12.2026 a hovel came only when nobody was free: with 5 to 10 peasants always at her fire her castle
    # stood at "114 of 114" people for 3000 ticks (team probes 21, 22 and 24). Then for two hours: the hovel first
    # only while fewer than eight were free - and once her books of food named an apple farm for every free
    # peasant, she stood at "42 of 42" from tick 4300 to 7300 with up to 23 of them at her fire (team probe 31).
    # Then only once her houses were full - and until the next one stood nobody came
    if s["housing"] - s["population"] < ROOM_AHEAD and HOVEL not in blocked:
        return HOVEL
    if s["population"] <= OPENING_PEOPLE:
        for code, number in OPENING:
            if lacks(code, number):
                return code
    if s.get("farms_owed") and lacks(APPLE_FARM, FARMS):
        return APPLE_FARM  # held back for the trees of her first group (FIRST_GROUP): due at any size of her castle
    return POST if lacks(POST) else None


def wanted(s, blocked=(), work=None):
    """The building the order above asks for, without looking at the wood. `work` is the workplace her reckoning names
    for a free peasant, or None."""
    return opening(s, blocked) or (work if free(s) > 0 else None)


def next_build(s, cost, blocked=(), work=None):
    """The next building, or None when nothing is wanted or the wood is missing. `cost` maps a code name to its wood."""
    want = wanted(s, blocked, work)
    if want is None or s["wood"] >= cost[want]:
        return want
    if free(s) <= 0:
        return None
    # too little wood for it, and a peasant sits at her fire with nothing to do
    if want == HOVEL and work is not None and s["wood"] >= cost[work]:
        # the workplace she can pay goes first - with 5 wood, full houses and no gold she built nothing, though an
        # apple farm costs just that (the fifth checker's S10)
        return work
    if not s["have"].get(HUT) and HUT not in blocked and s["wood"] >= cost[HUT]:
        # and nobody fells a tree: without a hut that wood may never come
        return HUT
    return None


def counted_in(s, code):
    """The state as it is once this building stands: its wood is spent, its workplaces wait for their people."""
    have = dict(s["have"])
    have[code] = have.get(code, 0) + 1
    crew = {**works.WORKS, **works.SERVICES}.get(code, {}).get("crew", 0)
    room = HOVEL_HOLDS if code == HOVEL else 0
    return dict(s, have=have, open_jobs=s["open_jobs"] + crew, housing=s["housing"] + room)
