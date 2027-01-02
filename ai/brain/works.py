"""What SamurAI's people can work at, and which workplace pays best.

Daniel 24.12.2026, 23:42: "Optimiere auf Wirtschaft ... kostenrechnen ... nicht sowas wie ich will 10k gold sondern
maximal" - and of her first economy, the same evening: "deine strat ist momentan auch nur bsiepiel nicht wirklich
logisch". Until then a free peasant got a woodcutter's hut or an apple farm in turn, and nothing else was ever built.

One reckoning for every workplace instead of a build list (Daniel 24.12.2026: "wir uns immer in kleinigkeiten
verstrickt haben"; 24.10.2026: nothing hard coded):

  a chain    the workplaces that turn nothing into one ware she can sell or eat: wheat farm, mill and bakery make bread,
             a quarry and its ox tethers bring stone
  its worth  the gold one worker of the chain brought in a game month: the pieces of its ware that came into her stock,
             at the market's price. Her starter counts the pieces from her own stock and her hands read the prices from
             the game (run.py, books; hands.py, prices) - nothing here is an estimate. A chain she has no count for,
             from this match or an earlier one, she tries: each of its workplaces once, the cheapest chain first -
             one chain at a time, beside what she knows to pay
  the stage  inside a chain the pile decides (Daniel 10.11.2026, of ale: "Brauerei, wenn Hopfen im Lager ist, Schenke,
             wenn Bier im Lager ist"): a workshop where its input lies in her store - the first one at once, another
             one while that pile still grows -, else another source
  first      what she cannot go on without: food while her people eat more than she has for a month, and wood when
             the workplace she wants costs more wood than she has

This file names the workplace. Where it stands is layout.py's business; whether the map has a place for it and what
she can pay is her starter's (run.py).
"""

import importlib.util
import math
import os
import sys


def _corpus():
    """Load ai.corpus once as singleton package even when works.py is loaded standalone."""
    module = sys.modules.get("ai.corpus")
    if module is not None:
        return module
    root = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
    if root not in sys.path:
        sys.path.insert(0, root)
    import ai.corpus as corpus

    return corpus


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
_CORPUS = _corpus()
_PHYS = _CORPUS.openshc_physics
VANILLA = _CORPUS.schema.VANILLA
_VANILLA_BALANCE_FP = _CORPUS.balance_fingerprint(VANILLA)
_WARE = _FACTS.WARE_RT
WOOD, HOPS, STONE, IRON, WHEAT, BREAD, CHEESE, MEAT, FRUIT, ALE, FLOUR, BOWS, SPEARS = (
    _WARE["WOOD"],
    _WARE["HOPS"],
    _WARE["STONE"],
    _WARE["IRON"],
    _WARE["WHEAT"],
    _WARE["BREAD"],
    _WARE["CHEESE"],
    _WARE["MEAT"],
    _WARE["FRUIT"],
    _WARE["ALE"],
    _WARE["FLOUR"],
    _WARE["BOWS"],
    _WARE["SPEARS"],
)  # source: ai/facts.py WARE_RT (1-based game RT_* ware IDs; eye.json lists ware n at index n - 1)
PITCH = _WARE["PITCH"]
PIKES = _WARE["PIKES"]
MACES = _WARE["MACES"]
SWORDS = _WARE["SWORDS"]
LEATHER = _WARE["LEATHER"]
IRON_ARMOR = _WARE["IRON_ARMOR"]
FOOD = _WARE["FOOD"]  # source: ai/facts.py WARE_RT["FOOD"] - the four kinds of food a granary holds
NAMES = {
    WOOD: "wood",
    HOPS: "hops",
    STONE: "stone",
    IRON: "iron",
    WHEAT: "wheat",
    BREAD: "bread",
    FRUIT: "fruit",
    ALE: "ale",
    FLOUR: "flour",
    BOWS: "bows",
    SPEARS: "spears",
}  # what a ware is called in the record of a match

HUT, APPLE_FARM = "BT_WOODCUTTERSHUT", "BT_APPLEFARM"
WHEAT_FARM, MILL, BAKERY = "BT_WHEATFARM", "BT_MILL", "BT_BAKERY"
HOP_FARM, BREWERY = "BT_HOPFARM", "BT_BREWERY"
QUARRY, OX_TETHER, IRON_MINE = "BT_QUARRY", "BT_OXTETHER", "BT_IRONMINE"
FLETCHER, POLETURNER, ARMOURY = "BT_FLETCHER", "BT_POLETURNER", "BT_ARMORY"
DAIRY_FARM, HUNTER, PITCH_RIG = "BT_DAIRYFARM", "BT_HUNTERSHUT", "BT_PITCHRIG"
BLACKSMITH, ARMOURER, TANNER = "BT_BLACKSMITH", "BT_ARMOURER", "BT_TANNER"
# the code names are VillageStudio/lib/gebaeude.json's "laufzeitName"

OXEN_PER_QUARRY = 2  # source: the PC's notes (docs/research/Wissensregister.md L41, measured in the League): two ox
# tethers carry what one quarry cuts. Not measured in vanilla - Daniel's to decide
WORKS = {
    HUT: {"makes": WOOD, "worker": 3, "crew": 1},
    APPLE_FARM: {"makes": FRUIT, "worker": 13, "crew": 1},
    WHEAT_FARM: {"makes": WHEAT, "worker": 11, "crew": 1},
    MILL: {"makes": FLOUR, "from": WHEAT, "worker": 15, "crew": 3},
    BAKERY: {"makes": BREAD, "from": FLOUR, "worker": 16, "crew": 1},
    HOP_FARM: {"makes": HOPS, "worker": 12, "crew": 1},
    BREWERY: {"makes": ALE, "from": HOPS, "worker": 17, "crew": 1},
    QUARRY: {"makes": STONE, "worker": 7, "crew": 3},
    OX_TETHER: {"makes": STONE, "serves": QUARRY, "per": OXEN_PER_QUARRY, "worker": 8, "crew": 1},
    IRON_MINE: {"makes": IRON, "worker": 31, "helper": 32, "crew": 2},
    FLETCHER: {"makes": BOWS, "worker": 4, "crew": 1},
    POLETURNER: {"makes": SPEARS, "worker": 18, "crew": 1},
}  # source: shc-lexicon buildings/<name>.json - "workers.unit_type" and "employees.game" of each workplace; what it
# makes and from what: the same files' notes on the worker (read from the game's code). "helper": the unit type of the
# rest of a crew that is not all of one kind - an iron mine has a miner and an iron fetcher (iron_mine.json,
# employees; team probe 18, 25.12.2026: 13 mines with 13 units of type 31 and 13 of type 32 - while she counted
# the miners alone, every mine was a workplace short of a worker for good, and its peasant was held back for it)
# the pieces of wood a workshop takes from her stockpile for one round. Without it bows and spears were reckoned as if
# their wood were free (the third checker's P15, 25.12.2026)
CROSSBOWS = (
    _WARE[
        "CROSSBOWS"
    ]  # source: ai/facts.py WARE_RT - beside the bow (17) and before the spear (19)
)
NAMES[CROSSBOWS] = "crossbows"
ALSO_MADE = {
    BOWS: (CROSSBOWS,)
}  # a fletcher makes bows or crossbows, whichever his panel is set to (shc-lexicon help_texts.json: "clicking on the
# bow or crossbow icon will change production to that weapon on the next production cycle"): both count for his chain
WOOD_TAKEN = {
    SPEARS: 1,
    BOWS: 2,
    CROSSBOWS: 3,
}  # source: shc-lexicon data/research/worker_states/helper_1_woodcutter_fletcher_poleturner.md, read from the
# game's code: "Wood needed: 1 for RT_SPEAR, 2 otherwise" (line 419), "2 for RT_BOW, 3 otherwise" (line 311)
WOOD_TAKEN_ALL = {
    **WOOD_TAKEN,
    PIKES: 2,
}
IRON_TAKEN = {
    MACES: 1,
    SWORDS: 1,
    IRON_ARMOR: 1,
}  # source: OpenSHC UpdateBlacksmith.cpp & UpdateArmorer.cpp (1 RT_IRON per craft round)
WORK_TICKS = {
    SPEARS: 366,
    PIKES: 480,
    BOWS: 600,
    CROSSBOWS: 550,
    MACES: 580,
    SWORDS: 660,
    LEATHER: 620,
    IRON_ARMOR: 720,
}  # source: measured - the spear in 4,026 rounds of the matches of the night to 25.12.2026, bow and crossbow in a hand test
# in the base game on 26.12.2026 (DD-Berichte/SAI/belege/2026-12-26_werkstaetten/kreislauf.txt, hand1_ergebnis.txt): the
# ticks its maker stands at his work for a round
A_ROUND = 1.5  # source: shc-lexicon army_rules.json, "workshops": pieces a round in every mode but the campaign
A_TILE, A_LOAD, A_WARE = (
    25,
    50,
    100,
)  # source: the same measurements - the ticks a tile of his way takes, and what a piece of wood and a finished ware take
# beside the way (a round of a poleturner: 531 ticks + 25.5 a tile; the crossbow 1,900 with 5 tiles to the wood and
# 5 to the armoury, reckoned 1,900)
CHAINS = {
    WOOD: (HUT,),
    FRUIT: (APPLE_FARM,),
    BREAD: (WHEAT_FARM, MILL, BAKERY),
    ALE: (HOP_FARM, BREWERY),
    STONE: (QUARRY, OX_TETHER),
    IRON: (IRON_MINE,),
    BOWS: (FLETCHER,),
    SPEARS: (POLETURNER,),
}  # the ware a chain ends in -> its workplaces, from the source to the last workshop
BOUGHT = (
    BREAD,
    ALE,
)  # source: the owner's order of 30.12.2026 (issue #413) - apples are the one food she grows, and the ale of her inns she buys: she builds no workplace for these
# Full 16-chain catalog activated whenever a non-vanilla LiveRuleset is supplied (`chains_for(rules)` / `works_for(rules)`).
EXTENDED_WORKS = {
    DAIRY_FARM: {"makes": CHEESE, "worker": 14, "crew": 1},
    HUNTER: {"makes": MEAT, "worker": 6, "crew": 1},
    PITCH_RIG: {"makes": PITCH, "worker": 10, "crew": 1},
    BLACKSMITH: {"makes": MACES, "worker": 19, "crew": 1},
    ARMOURER: {"makes": IRON_ARMOR, "worker": 20, "crew": 1},
    TANNER: {"makes": LEATHER, "worker": 21, "crew": 1},
}
ALL_WORKS = {**WORKS, **EXTENDED_WORKS}
ALL_CHAINS = {
    **CHAINS,
    CHEESE: (DAIRY_FARM,),
    MEAT: (HUNTER,),
    PITCH: (PITCH_RIG,),
    PIKES: (POLETURNER,),
    MACES: (BLACKSMITH,),
    SWORDS: (BLACKSMITH,),
    LEATHER: (DAIRY_FARM, TANNER),
    IRON_ARMOR: (ARMOURER,),
}
ALL_NAMES = {
    **NAMES,
    CHEESE: "cheese",
    MEAT: "meat",
    PITCH: "pitch",
    PIKES: "pikes",
    MACES: "maces",
    SWORDS: "swords",
    LEATHER: "leather",
    IRON_ARMOR: "iron_armor",
}
FROM_THE_MAP = (
    STONE,
    IRON,
)  # the chains whose first workplace stands on a deposit of the map (Daniel 15.11.2026: "alle sichtbaren Ressourcen
# auf dem Feld genutzt werden, also alle Steinbrueche und Eisenminen")
FROM_THE_MAP_ALL = (STONE, IRON, PITCH)
STORE = {
    FLETCHER: ARMOURY,
    POLETURNER: ARMOURY,
}  # a workshop whose ware lies in an armoury: she builds one before the first of them
STORE_ALL = {
    **STORE,
    BLACKSMITH: ARMOURY,
    ARMOURER: ARMOURY,
    TANNER: ARMOURY,
}
INN, WELL = "BT_INN", "BT_WELL"  # VillageStudio/lib/gebaeude.json, "laufzeitName"
SERVICES = {
    INN: {"worker": 36, "crew": 1},
    WELL: {"worker": 53, "crew": 1},
}  # source: shc-lexicon buildings/inn.json and well.json, "workers.unit_type" and "employees.game" - buildings that
# take a peasant and bring no ware: the innkeeper and the fire watch. Until 25.12.2026 they were in no count of open
# jobs: the peasant an inn or a well waited for read as free, and the next workplace or the post took him (the sixth
# checker's T15)


def _is_non_vanilla_rules(rules) -> bool:
    if rules is None or rules is VANILLA:
        return False
    return _CORPUS.balance_fingerprint(rules) != _VANILLA_BALANCE_FP


def chains_for(rules=None):
    """Return the classic 8-chain dict for Vanilla/None, or the full 16-chain catalog for non-vanilla `rules`."""
    return ALL_CHAINS if _is_non_vanilla_rules(rules) else CHAINS


def works_for(rules=None):
    """Return the classic WORKS dict for Vanilla/None, or ALL_WORKS (16 chains) for non-vanilla `rules`."""
    return ALL_WORKS if _is_non_vanilla_rules(rules) else WORKS


def ox_load(rules=None, fear=0, skirmish=True):
    """Effective stone pieces hauled per ox trip (`ComputeGoodsProduced.cpp`: 12 Vanilla F0, 8 Ascension F0)."""
    return _PHYS.effective_delivery(VANILLA if rules is None else rules, STONE, fear, skirmish)


def iron_load(rules=None, fear=0, skirmish=True):
    """Effective iron pieces hauled per iron fetcher trip (`ComputeGoodsProduced.cpp`: 1.5 Vanilla F0, 2.0 Ascension F0)."""
    return _PHYS.effective_delivery(VANILLA if rules is None else rules, IRON, fear, skirmish)


def quarry_oxen_needed(dist, rules=None, fear=0, skirmish=True, *, quarries=1):
    """Integer ox tethers required for a quarry cluster (`ceil(sum(demand_i))`).

    Computes `ceil(n_quarries * demand_per_quarry)` across the whole cluster rather than
    rounding per quarry before multiplying (e.g. 5 quarries at `d=30` need `ceil(5 * 1.196) = 6`
    tethers, NOT `5 * 2 = 10`). `dist` may be a scalar distance (with `quarries=n`) or a
    sequence of per-quarry distances.
    """
    active = VANILLA if rules is None else rules
    if isinstance(dist, (list, tuple)):
        if not dist:
            return 0
        total = sum(_PHYS.quarry_ox_ratio(d, active, fear, skirmish) for d in dist)
        return max(1, math.ceil(total))
    n_quarries = int(quarries)
    if n_quarries <= 0:
        return 0
    ratio = _PHYS.quarry_ox_ratio(dist, active, fear, skirmish)
    return max(1, math.ceil(n_quarries * ratio))


def bread_next_stage(
    have,
    goods=None,
    rising=(),
    *,
    rules=None,
    fear=0,
    mill_dist=6.0,
    farm_dist=15.0,
    bakery_dist=6.0,
    skirmish=True,
):
    """Flow-balanced Bread chain stage selector respecting OpenSHC `UpdateMill.cpp` 300-tick single-grinder mutex.

    Even though a Mill employs 3 millers, only ONE miller may grind inside the mill at a time
    (`unitID != 0 || killingPitField != 0`, `outpostRelatedUnk4 = 300`). This computes wheat
    inflow, total mill mutex flour ceiling, and bakery flour consumption so a growing bread
    economy adds a second Mill before wheat piles up infinitely behind one mutex-bound Mill.
    """
    active = VANILLA if rules is None else rules
    goods = goods or {}
    farms = have.get(WHEAT_FARM, 0)
    mills = have.get(MILL, 0)
    bakeries = have.get(BAKERY, 0)

    if farms == 0:
        if goods.get(FLOUR, 0) > 0 and bakeries == 0:
            return BAKERY
        if goods.get(WHEAT, 0) > 0 and mills == 0:
            return MILL
        return WHEAT_FARM
    if mills == 0:
        return MILL if goods.get(WHEAT, 0) > 0 else WHEAT_FARM
    if bakeries == 0:
        if goods.get(FLOUR, 0) > 0:
            return BAKERY
        # Fall through to flow check once mill stands
        return BAKERY if farms >= 2 else WHEAT_FARM

    # Steady-state monthly throughput per stage (all in units of flour/wheat equivalents per month)
    wheat_per_farm = (
        _PHYS.effective_delivery(active, WHEAT, fear, skirmish)
        * _PHYS.MONTH_TICKS
        / (_PHYS.WHEAT_WORK_TICKS + _PHYS.WHEAT_TILE_TICKS * max(1.0, farm_dist))
    )
    flour_cap_per_mill = _PHYS.mill_mutex_flour_cap(active, fear, mill_dist, skirmish)
    flour_per_bakery = _PHYS.MONTH_TICKS / (
        _PHYS.BAKER_WORK_TICKS + _PHYS.BAKER_TILE_TICKS * max(1.0, bakery_dist)
    )

    wheat_supply = farms * wheat_per_farm
    mill_cap = mills * flour_cap_per_mill
    bakery_cap = bakeries * flour_per_bakery

    # Priority 1: Mill mutex bottleneck (wheat inflow exceeds mill ceiling, or wheat pile is rising)
    if wheat_supply > mill_cap * 1.05 or (goods.get(WHEAT, 0) >= 6 and WHEAT in rising):
        return MILL
    # Priority 2: Bakery bottleneck (flour supply exceeds bakery capacity, or flour is rising)
    flour_available = min(wheat_supply, mill_cap)
    if flour_available > bakery_cap * 1.05 or (goods.get(FLOUR, 0) >= 2 and FLOUR in rising):
        return BAKERY
    # Priority 3: Expand wheat farms
    return WHEAT_FARM


def at_work(code, workers):
    """How many units of hers are of the kinds that work at this kind of workplace. `workers`: unit type -> units."""
    work = ALL_WORKS[code]
    return workers.get(work["worker"], 0) + workers.get(work.get("helper"), 0)


def waiting(have, workers, rules=None):
    """{code name: how many of its workplaces wait for a worker}. `have`: code name -> buildings of hers; `workers`: unit type ->
    units."""
    table = works_for(rules)
    found = {
        code: have.get(code, 0) * work["crew"] - at_work(code, workers)
        for code, work in table.items()
    }
    if table is WORKS:
        for code, work in EXTENDED_WORKS.items():
            if have.get(code, 0) > 0:
                found[code] = have[code] * work["crew"] - at_work(code, workers)
    for code, work in SERVICES.items():
        found[code] = have.get(code, 0) * work["crew"] - workers.get(work["worker"], 0)
    return {code: number for code, number in found.items() if number > 0}


def open_jobs(have, workers, rules=None):
    """How many workplaces of hers wait for a worker (waiting)."""
    return sum(waiting(have, workers, rules=rules).values())


def staffed(product, have, workers, rules=None):
    """How many people work in the chain that ends in `product`."""
    chains, table = chains_for(rules), ALL_WORKS
    stages = chains.get(product, ALL_CHAINS[product])
    return sum(
        min(have.get(code, 0) * table[code]["crew"], at_work(code, workers)) for code in stages
    )


def stage(product, have, goods, rising=(), *, rules=None, dist=None, fear=0):
    """The workplace to add to a chain - the pile decides, from the end of the chain backwards: a workshop whose input
    lies in her store when she has none of that workshop yet, or when that pile has grown since the month began
    (`rising`); a carrier while a workplace it serves has fewer than it takes; else the chain's source."""
    if rules is not None and product == BREAD:
        return bread_next_stage(have, goods, rising, rules=rules, fear=fear)
    chains, table = chains_for(rules), ALL_WORKS
    stages = chains.get(product, ALL_CHAINS[product])
    for code in reversed(stages[1:]):
        work = table[code]
        if "serves" in work:
            n_served = have.get(work["serves"], 0)
            if n_served <= 0:
                continue
            if rules is not None and dist is not None and code == OX_TETHER:
                needed = quarry_oxen_needed(dist, rules=rules, fear=fear, quarries=n_served)
            else:
                needed = work["per"] * n_served
            if have.get(code, 0) < needed:
                return code
            continue
        source = work.get("from")
        if source is None:
            # e.g. Tanner depends on Dairy Farm herd (cows), not stockpile resource
            if have.get(stages[0], 0) > 0 and not have.get(code, 0):
                return code
            continue
        if goods.get(source, 0) > 0 and (not have.get(code) or source in rising):
            return code
    return stages[0]


def complete(ware, workers, rules=None):
    """Whether every workplace of the chain that ends in this ware has somebody at work: only then can the chain
    bring its ware. A hop farm without a brewery, a wheat farm without mill and bakery or a quarry without an ox
    brings nothing yet - that says nothing about the chain (the fourth checker's Q4, 25.12.2026)."""
    chains = chains_for(rules)
    stages = chains.get(ware, ALL_CHAINS[ware])
    return all(at_work(code, workers) > 0 for code in stages)


def worth(pieces, price, people, taken=0):
    """The gold one worker of a chain brought in a month: `pieces` of its ware at `price` each, less the gold
    `taken` (what its workshop took from her stockpile to make them, WOOD_TAKEN), shared among the `people` who
    work in it. None without anybody in it."""
    return (pieces * price - taken) / people if people else None


def round_ticks(ware, way):
    """The ticks a round of a workshop takes: he fetches the wood/iron a piece at a time, works, carries the ware to the
    armoury and comes back. `way`: (tiles from its entrance to the wood/stockpile, tiles to the armoury), shops.py."""
    to_stockpile, to_armoury = way
    fetches = WOOD_TAKEN_ALL.get(ware, 0) + IRON_TAKEN.get(ware, 0) + (1 if ware == LEATHER else 0)
    fetching = fetches * (2 * to_stockpile * A_TILE + A_LOAD)
    return WORK_TICKS[ware] + fetching + 2 * to_armoury * A_TILE + A_WARE


def a_round(ware, price, wood, *, iron=0, rules=None, fear=0):
    """The gold a round of a workshop leaves: its pieces at `price` each, less input wood/iron."""
    deliv = A_ROUND if rules is None else _PHYS.effective_delivery(rules, ware, fear)
    return deliv * price - WOOD_TAKEN_ALL.get(ware, 0) * wood - IRON_TAKEN.get(ware, 0) * iron


def wood_in(ware, pieces, rules=None, fear=0):
    """The wood so many pieces of this ware took from her stockpile; none for a ware no workshop of hers makes of it."""
    deliv = A_ROUND if rules is None else _PHYS.effective_delivery(rules, ware, fear)
    return pieces * WOOD_TAKEN_ALL.get(ware, 0) / deliv if deliv else 0.0


def by_place(ware, way, price, wood, month, *, iron=0, rules=None, fear=0):
    """The gold its worker brings in a month of so many ticks at a place with this `way`."""
    return (
        month
        / round_ticks(ware, way)
        * a_round(ware, price, wood, iron=iron, rules=rules, fear=fear)
    )


def from_the_start(ware, way, ticks):
    """The share of `ticks` that has come in as wares when they are over, for a new workshop: on the mean its man is in the middle
    of a round then (as ground.from_the_start says it of a farm and a mine)."""
    return max(0.0, 1 - round_ticks(ware, way) / 2 / ticks)


def choose(
    offers,
    worths,
    wood,
    hungry=False,
    trying=(),
    own=None,
    dear=None,
    trial=True,
    feeding=None,
    dearest=None,
):
    """The workplace for a free peasant: (code name, the chain's ware, why) or None.
    `offers`: ware -> {"code", "wood", "new"} - for every chain the map has a place for and she can pay the gold of,
    the workplace stage() names, the wood it costs, and whether she has no such workplace yet. `worths`: ware -> the
    gold a worker of that chain brings in a month; a chain without a number is not known. `wood`: the wood she can
    pay with - her own and what her spare gold buys at her market; `own`: her own wood alone (None: all of it is
    hers). `hungry`: her people eat more than she has for a month. `trying`: the chains she has begun and has no
    number for yet. `trial`: whether she may begin a new chain now (her starter allows one a game month). `dear`:
    ware -> what a worker of that chain is worth while she has to buy its ware: his pieces at the price the market
    takes from her. `feeding`: the chains of food that feed her people soon (None: every one) - only those come
    first while she is hungry. `dearest`: ware -> what a piece of it sells for - of the chains she has no number
    for, the one whose ware sells dearest is tried first.
    Why: "food" - she is hungry, and this is her best chain of food; "trial" - a workplace of a chain she has no
    number for; "worth" - the chain whose workers bring most; "wood" - a woodcutter instead of the workplace her
    reckoning names: she would have to buy the wood for that one, and what a woodcutter saves her at the market is
    at least what a worker of that chain brings. None: nothing to add, or she waits for wood."""
    own = wood if own is None else own
    food = {
        ware: offer
        for ware, offer in offers.items()
        if ware in FOOD and (feeding is None or ware in feeding)
    }
    want = _best(food, worths, trying, wood, trial, dearest) if hungry else None
    why = "food"
    if want is None:
        want = _best(offers, worths, trying, wood, trial, dearest)
        why = None if want is None else "trial" if worths.get(want) is None else "worth"
    if want is None:
        return None
    hut = offers.get(WOOD)
    if (
        why == "worth"
        and want != WOOD
        and offers[want]["wood"] > own
        and hut
        and hut["wood"] <= own
    ):
        if (dear or {}).get(WOOD, 0) >= worths[want]:
            return hut["code"], WOOD, "wood"
    if offers[want]["wood"] <= wood:
        return offers[want]["code"], want, why
    return None


def _best(offers, worths, trying=(), wood=None, trial=True, dearest=None):
    """The chain to add to. A chain under trial goes on as soon as its pile has reached a workplace she has not built
    yet. Else a new chain is tried: a chain of food while she has a number for none (her people eat), then what lies
    in the map's ground (FROM_THE_MAP), then the chain whose ware sells dearest (`dearest`: ware -> price), of two
    such the cheaper to build. Until 25.12.2026 the cheapest to build came first: stone and iron in her fifth and
    sixth month, and Daniel saw no quarry and no growth even after minutes. A new chain is
    begun when her starter allows one (`trial`: one a game month) and
    she has the wood for it and for a workplace of the best chain she knows beside it: the first one of that order
    she has the wood for - with only the very first one asked, a quarry she could not pay held back every other
    trial (the seventh checker's U14). Every workplace of a trial is
    built once: while it waits for its number her free peasants go to the chain she knows to bring most. Only while
    she knows no chain at all is a new one begun whenever a peasant is free.
    In team probe 16 (25.12.2026) every chain was under trial at once and nothing was known: her peasants waited for
    numbers - 26 people at tick 20000 instead of 92. With one trial at a time (team probe 17) a wheat farm held
    every other trial back for 7000 ticks, and stone and iron were never tried."""
    unknown = [ware for ware, offer in offers.items() if worths.get(ware) is None and offer["new"]]
    known = [ware for ware in offers if worths.get(ware) is not None]
    going = [ware for ware in unknown if ware in trying]
    fresh = [ware for ware in unknown if ware not in trying]
    best = max(known, key=lambda ware: (worths[ware], -ware), default=None)
    trials = going or (fresh if trial or best is None else [])
    if trials:
        price = dearest or {}
        unfed = all(worths.get(ware) is None for ware in FOOD)

        def rank(ware):
            first = ware in FOOD and unfed
            return (
                not first,
                ware not in FROM_THE_MAP,
                -price.get(ware, 0),
                offers[ware]["wood"],
                ware,
            )

        for ware in sorted(trials, key=rank):
            beside = offers[best]["wood"] if best is not None and ware not in going else 0
            if wood is None or offers[ware]["wood"] + beside <= wood:
                return ware
    return best


def feeds_soon(offers, have):
    """The chains of food whose offered workplace feeds her people soon: a farm whose harvest they eat, the last
    workshop of a longer chain, or any workplace of a chain whose last workshop stands. A wheat farm alone feeds
    nobody: with her apple farms held back she built six of them "against hunger" by tick 5000, and no mill (team
    probe 19, 25.12.2026)."""
    soon = set()
    for ware, offer in offers.items():
        if ware not in FOOD:
            continue
        last = ALL_CHAINS[ware][-1]
        if offer["code"] == last or have.get(last):
            soon.add(ware)
    return soon
