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

WOOD, HOPS, STONE, IRON, WHEAT, BREAD, CHEESE, MEAT, FRUIT, ALE, FLOUR, BOWS, SPEARS = (
    2,
    3,
    4,
    6,
    9,
    10,
    11,
    12,
    13,
    14,
    16,
    17,
    19,
)  # source: shc-lexicon goods.json, "rt" - the wares by the numbers the market's trade command takes; the eye's list
# holds ware n at entry n - 1
FOOD = (
    BREAD,
    CHEESE,
    MEAT,
    FRUIT,
)  # source: the same file - the four kinds of food a granary holds
PITCH = 7  # source: shc-lexicon goods.json, "rt" - she builds no rig and no ditch for it. What she starts with is for sale: in
# probe 2 of 31.12.2026 the 20 hops, 25 wheat and 48 pitch a deathmatch starts with (shc-lexicon game_rules.json, start_goods) still
# lay in six parts of her stockpile at tick 91294; the market pays 840 gold for them
NAMES = {
    PITCH: "pitch",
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
    18  # source: shc-lexicon goods.json, "rt" - beside the bow (17) and before the spear (19)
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
WORK_TICKS = {
    SPEARS: 366,
    BOWS: 600,
    CROSSBOWS: 550,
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
BOUGHT = (BREAD, ALE)  # source: the owner's order of 30.12.2026 (issue #413) - apples are the one food she grows, and the ale of her inns she buys: she builds no workplace for these
FROM_THE_MAP = (
    STONE,
    IRON,
)  # the chains whose first workplace stands on a deposit of the map (Daniel 15.11.2026: "alle sichtbaren Ressourcen
# auf dem Feld genutzt werden, also alle Steinbrueche und Eisenminen")
STORE = {
    FLETCHER: ARMOURY,
    POLETURNER: ARMOURY,
}  # a workshop whose ware lies in an armoury: she builds one before the first of them
INN, WELL = "BT_INN", "BT_WELL"  # VillageStudio/lib/gebaeude.json, "laufzeitName"
SERVICES = {
    INN: {"worker": 36, "crew": 1},
    WELL: {"worker": 53, "crew": 1},
}  # source: shc-lexicon buildings/inn.json and well.json, "workers.unit_type" and "employees.game" - buildings that
# take a peasant and bring no ware: the innkeeper and the fire watch. Until 25.12.2026 they were in no count of open
# jobs: the peasant an inn or a well waited for read as free, and the next workplace or the post took him (the sixth
# checker's T15)


def at_work(code, workers):
    """How many units of hers are of the kinds that work at this kind of workplace. `workers`: unit type -> units."""
    work = WORKS[code]
    return workers.get(work["worker"], 0) + workers.get(work.get("helper"), 0)


def waiting(have, workers):
    """{code name: how many of its workplaces wait for a worker}. `have`: code name -> buildings of hers; `workers`: unit type ->
    units."""
    found = {
        code: have.get(code, 0) * work["crew"] - at_work(code, workers)
        for code, work in WORKS.items()
    }
    for code, work in SERVICES.items():
        found[code] = have.get(code, 0) * work["crew"] - workers.get(work["worker"], 0)
    return {code: number for code, number in found.items() if number > 0}


def open_jobs(have, workers):
    """How many workplaces of hers wait for a worker (waiting)."""
    return sum(waiting(have, workers).values())


def staffed(product, have, workers):
    """How many people work in the chain that ends in `product`."""
    return sum(
        min(have.get(code, 0) * WORKS[code]["crew"], at_work(code, workers))
        for code in CHAINS[product]
    )


def stage(product, have, goods, rising=()):
    """The workplace to add to a chain - the pile decides, from the end of the chain backwards: a workshop whose input
    lies in her store when she has none of that workshop yet, or when that pile has grown since the month began
    (`rising`); a carrier while a workplace it serves has fewer than it takes; else the chain's source."""
    stages = CHAINS[product]
    for code in reversed(stages[1:]):
        work = WORKS[code]
        if "serves" in work:
            if have.get(code, 0) < work["per"] * have.get(work["serves"], 0):
                return code
            continue
        source = work["from"]
        if goods.get(source, 0) > 0 and (not have.get(code) or source in rising):
            return code
    return stages[0]


def complete(ware, workers):
    """Whether every workplace of the chain that ends in this ware has somebody at work: only then can the chain
    bring its ware. A hop farm without a brewery, a wheat farm without mill and bakery or a quarry without an ox
    brings nothing yet - that says nothing about the chain (the fourth checker's Q4, 25.12.2026)."""
    return all(at_work(code, workers) > 0 for code in CHAINS[ware])


def worth(pieces, price, people, taken=0):
    """The gold one worker of a chain brought in a month: `pieces` of its ware at `price` each, less the gold
    `taken` (what its workshop took from her stockpile to make them, WOOD_TAKEN), shared among the `people` who
    work in it. None without anybody in it."""
    return (pieces * price - taken) / people if people else None


def round_ticks(ware, way):
    """The ticks a round of a workshop takes: he fetches the wood a piece at a time, works, carries the ware to the
    armoury and comes back. `way`: (tiles from its entrance to the wood, tiles to the armoury), shops.py."""
    to_wood, to_armoury = way
    fetching = WOOD_TAKEN[ware] * (2 * to_wood * A_TILE + A_LOAD)
    return WORK_TICKS[ware] + fetching + 2 * to_armoury * A_TILE + A_WARE


def a_round(ware, price, wood):
    """The gold a round of a workshop leaves: its pieces at `price` each, less the wood it takes at `wood` a piece."""
    return A_ROUND * price - WOOD_TAKEN[ware] * wood


def wood_in(ware, pieces):
    """The wood so many pieces of this ware took from her stockpile; none for a ware no workshop of hers makes of it."""
    return pieces * WOOD_TAKEN.get(ware, 0) / A_ROUND


def by_place(ware, way, price, wood, month):
    """The gold its worker brings in a month of so many ticks at a place with this `way`."""
    return month / round_ticks(ware, way) * a_round(ware, price, wood)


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
    # what lies in the map's ground does not wait for its month: in match 20261230T215724Z she had 10,000 gold and neither a quarry nor
    # a mine at tick 4,910
    trials = going or (
        fresh if trial or best is None else [ware for ware in fresh if ware in FROM_THE_MAP]
    )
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
        last = CHAINS[ware][-1]
        if offer["code"] == last or have.get(last):
            soon.add(ware)
    return soon
