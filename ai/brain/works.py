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
    IRON_MINE: {"makes": IRON, "worker": 31, "crew": 2},
    FLETCHER: {"makes": BOWS, "worker": 4, "crew": 1},
    POLETURNER: {"makes": SPEARS, "worker": 18, "crew": 1},
}  # source: shc-lexicon buildings/<name>.json - "workers.unit_type" and "employees.game" of each workplace; what it
# makes and from what: the same files' notes on the worker (read from the game's code)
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
STORE = {
    FLETCHER: ARMOURY,
    POLETURNER: ARMOURY,
}  # a workshop whose ware lies in an armoury: she builds one before the first of them


def open_jobs(have, workers):
    """Workplaces that wait for a worker. `have`: code name -> buildings of hers; `workers`: unit type -> units."""
    return sum(
        max(0, have.get(code, 0) * work["crew"] - workers.get(work["worker"], 0))
        for code, work in WORKS.items()
    )


def staffed(product, have, workers):
    """How many people work in the chain that ends in `product`."""
    return sum(
        min(have.get(code, 0) * WORKS[code]["crew"], workers.get(WORKS[code]["worker"], 0))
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


def worth(pieces, price, people):
    """The gold one worker of a chain brought in a month: `pieces` of its ware at `price` each, shared among the
    `people` who work in it. None without anybody in it."""
    return pieces * price / people if people else None


def choose(offers, worths, wood, hungry=False, trying=()):
    """The workplace for a free peasant: (code name, the chain's ware, why) or None.
    `offers`: ware -> {"code", "wood", "new"} - for every chain the map has a place for and she can pay the gold of,
    the workplace stage() names, the wood it costs, and whether she has no such workplace yet. `worths`: ware -> the
    gold a worker of that chain brings in a month; a chain without a number is not known. `hungry`: her people eat
    more than she has for a month. `trying`: the chains she has begun and has no number for yet.
    Why: "food" - she is hungry, and this is her best chain of food; "trial" - a workplace of a chain she has no
    number for; "worth" - the chain whose workers bring most; "wood" - a woodcutter, because the workplace she
    wants costs more wood than she has. None: nothing to add, or she waits for wood."""
    food = {ware: offer for ware, offer in offers.items() if ware in FOOD}
    want = _best(food, worths, trying, wood) if hungry else None
    why = "food"
    if want is None:
        want = _best(offers, worths, trying, wood)
        why = None if want is None else "trial" if worths.get(want) is None else "worth"
    if want is None:
        return None
    if offers[want]["wood"] <= wood:
        return offers[want]["code"], want, why
    hut = offers.get(WOOD)
    if hut and want != WOOD and hut["wood"] <= wood:
        return hut["code"], WOOD, "wood"
    return None


def _best(offers, worths, trying=(), wood=None):
    """The chain to add to. A chain under trial goes on as soon as its pile has reached a workplace she has not built
    yet. Else a new chain is tried - the cheapest first -, but only one at a time: while a trial waits for its
    number, her free peasants go to the chain she knows to bring most. In team probe 16 (25.12.2026) every chain was
    under trial at once and her peasants waited for numbers: 26 people at tick 20000 instead of 92.
    Only while she knows no chain at all are several tried side by side. And a new trial begins only with wood to
    spare: enough for it and for a workplace of the best chain she knows - a trial never takes the wood of what
    she knows to pay."""
    unknown = [ware for ware, offer in offers.items() if worths.get(ware) is None and offer["new"]]
    known = [ware for ware in offers if worths.get(ware) is not None]
    going = [ware for ware in unknown if ware in trying]
    fresh = [ware for ware in unknown if ware not in trying]
    best = max(known, key=lambda ware: (worths[ware], -ware), default=None)
    trials = going or ([] if trying and known else fresh)
    if trials:
        trial = min(trials, key=lambda ware: (offers[ware]["wood"], ware))
        beside = offers[best]["wood"] if best is not None and trial not in going else 0
        if wood is None or offers[trial]["wood"] + beside <= wood:
            return trial
    return best
