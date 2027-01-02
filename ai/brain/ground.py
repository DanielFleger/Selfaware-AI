"""How SamurAI divides the ground around her keep: where her stockpile, her granary and her living quarter go.

Daniel 25.12.2026, on how he opens a match: he moves it at once, in the first tick, as near as can be to iron, stone and
wood (the wood runs out some day), and leaves enough room for proper workshops beside it -
read as the stockpile, which the game puts beside her keep. Until then hers stayed there: in his three matches of that
day her woodcutters, miners and oxen walked 43 to 50 tiles to it (belege/2026-12-25_eroeffnung/laufzeit_je_art.txt).

One reckoning over the places the game itself calls free, once a match, before she builds anything (divided):

  the granary     where the farms around it bring most apples: the farther the farm, the fewer
  the fields      the places of her first farms, the nearest to the granary first: nothing else is built there
  the stockpile   where wood, stone and iron ore bring most gold a month. The way counts for each of them differently:
                  a woodcutter carries his load there and walks back (48 ticks a tile), the iron waits for the mine
                  as long as the way is shorter than about 48 tiles, and of the stone a longer way only costs oxen.
                  Around it lies its yard, the ground for her workshops: no ore, and every field in it is a farm less
  the quarter     where nothing of that lies, beside her keep: hovels, the market

What a place is worth is counted from her people's rounds as they were measured in those three matches; the prices are
the market's own. How far a way is: its longer side. On Green Haven that times the ticks a tile was the game's own way
in 9 of 10 pairs (belege/2026-12-25_eroeffnung/entfernung_gegen_laufzeit.txt); whether there is a way at all her
starter asks the game (ai/run.py, divide).

"belege" is DD-Berichte/SAI/belege. In the catalog (ai/catalog/tactics.json) this is part of eco.short_paths.
"""

import heapq
import importlib.util
import math
import os
import sys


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


def _corpus():
    """Load ai.corpus once as singleton package even when ground.py is loaded standalone."""
    module = sys.modules.get("ai.corpus")
    if module is not None:
        return module
    root = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
    if root not in sys.path:
        sys.path.insert(0, root)
    import ai.corpus as corpus

    return corpus


_CORPUS = _corpus()
_PHYS = _CORPUS.openshc_physics
_SCHEMA = _CORPUS.schema
VANILLA = _SCHEMA.VANILLA
MONTH_TICKS = _FACTS.MONTH_TICKS  # source: ai/facts.py - a week has 200 ticks, a month 4 weeks
STOCKPILE_SIDE = 5  # source: VillageStudio/lib/gebaeude.json, "b" of the entry with mapper 52
FARM_SIDE = 10  # source: the same file, "b" of the entry with mapper 72 (the apple farm)
GRANARY_SIDE = _FACTS.BUILDING_SIDE[_FACTS.GRANARY_TYPE]  # source: ai/facts.py BUILDING_SIDE

# --- what a way costs, by ware (measured 25.12.2026, belege/2026-12-25_eroeffnung) ---
WOOD_LOAD = 18  # source: belege/2026-12-25_lexikon-armee/holz_gang_zerlegt.txt - pieces of wood a woodcutter brings in one round
WOOD_ROUND, WOOD_TILE = (
    3700,
    48,
)  # source: laufzeit_je_art.txt - 66 rounds: 3701 ticks (median) without the way to the stockpile, and 24 a tile there and back
IRON_LOAD, IRON_ROUND = (
    1.5,
    1695,
)  # source: PC register L37 - a mine gives 1.5 pieces every 1695 ticks, however short the way; Daniel's matches of 25.12.2026: 1640 to 1711 in the middle for the mines 49 to 51 tiles off (belege/2026-12-25_lexikon-armee/eisen_je_mine_heute.txt)
IRON_REST, IRON_TILE = (
    160,
    32,
)  # source: laufzeit_je_art.txt - 163 rounds: the carrier's own round, 158 ticks without the way and 16 a tile there and back
STONE_A_MONTH = (
    _PHYS.QUARRY_STONE_PER_MONTH
)  # unified with openshc_physics.QUARRY_STONE_PER_MONTH (3.2)
FIRST_STONE = 1468  # source: the same file - ticks from a stone pile to its first stone, the middle of 25 (1066 to 2468)
FIRST_APPLES = 1740  # source: belege/2026-12-30_wirtschaft/apfel_spaetere_farmen.txt - ticks from a farm to its first load, the middle of 588 farms built from tick 2000 on (the ones of her opening wait longer for their farmer: 2824)
APPLE_LOAD = 4.5  # source: belege/2026-12-30_wirtschaft/ladungen.txt - 2829 loads of 4 apples and 2294 of 5 in recorded matches
OX_LOAD = 12  # source: shc-lexicon worker_states/helper_4_quarry_ox_iron.md - pieces of stone an ox carries
OX_REST = (
    8 * (40 + 64) + 600
)  # source: the same file and laufzeit_je_art.txt - the stone man loads his ox in eight
# walks to the pile (40 ticks of waiting each, 64 on the way when the tether stands beside it); 600 more were measured
OX_TILE = 32  # source: laufzeit_je_art.txt - he and his ox walk to the stockpile and back, 16 ticks a tile each way
QUARRY_TILES, MINE_TILES = (
    36,
    16,
)  # source: VillageStudio/lib/gebaeude.json - a quarry covers 6 x 6 tiles, an iron mine 4 x 4
APPLES_NEAR, APPLES_TILE, APPLES_FAR = (
    3.55,
    0.052,
    1.5,
)  # source: aepfel_je_entfernung.txt - apples a farmer brings in a month: 3.2 from 5 to 9 tiles, 2.2 from 20 to 24, 1.5 from 40 on

# --- her own choices ---
HUTS = 10  # source: Daniel 25.12.2026 (not sparing with woodcutters, a good ten) - so many trees nearest to a place count for it
FARMS = 15  # source: own choice SAI 25.12.2026, not measured - Daniel's to decide: so many farms count for a granary's place.
# Her granary fed 5 to 34 farms in his matches of that day, and the first ones bring apples for the longest time
SEARCH = (
    _FACTS.THREAT_RADIUS
)  # source: ai/facts.py THREAT_RADIUS - no store of hers farther from her keep: whoever comes
# within these 40 tiles her defence answers, a store beyond them would stand alone
MAPPED = 60  # source: own choice SAI 25.12.2026, not measured - Daniel's to decide: so far around her keep she has the
# game name every free place, for her stores and the farms at them. 121 x 121 tiles; on 06.10.2026 the game answered
# for the whole map of 400 x 400 in less than a second (docs/research/Meilensteine.md, M13b)
AROUND, ROOM = (
    8,
    0.6,
)  # source: src/selfaware/macro/standort.py (the earlier SamurAI's place for a stockpile): of the
# 21 x 21 tiles around it - eight on each side - 60 in 100 have to be free, for the workshops
FARTHER = 1.5  # source: own choice SAI 25.12.2026, not measured - Daniel's to decide: every other keep has to be so many times as far from her store as her own keep
BETTER = 4  # source: reckoned 25.12.2026 - so many gold a month more a place has to bring than the one the game gave her:
# the move may cost her 40 gold of wood (run.py, LEFT_BEHIND), and a building has 12 game months to bring its price back
# (economy.py, PAYBACK_MONTHS). No more than that: Daniel moves his stockpile in every match, "sofort"
RINGS = (
    10,
    20,
    30,
    40,
)  # source: the numbers above - what a farm brings falls evenly up to 40 tiles and not beyond
LAID_OUT = 24  # source: own choice SAI 25.12.2026, not measured - so many places for a granary are laid out farm by farm
NEARLY = 0.9  # source: own choice SAI 25.12.2026, not measured - Daniel's to decide: of the places that bring nine
# tenths of what the best one brings beyond today's she takes the one nearest to her keep. On Green Haven a place 13
# tiles from the keep of place 2 gained 47 gold a month, one 28 tiles off 70 (lagerplatz_nach_ertrag.txt)
STEP, STORE_STEP = (
    2,
    3,
)  # source: own choice SAI 25.12.2026, not measured - of the places for a farm she looks at every second tile, of those
# for a store at every third: three tiles more for each of her ten woodcutters are 3 to 5 gold a month (wood)
WALLED = 1  # source: ai/brain/castle.py, reserved - a granary's ring of wall and its pits
PARTS = 4  # source: shc-lexicon buildings/stockpile.json - a stockpile block has four parts, each listed as a building
QUARTER_OFF = 16  # source: ai/brain/layout.py QUARTER_OFF - how far from her keep the middle of her living quarter lies
SIDES = ((1, 0), (1, 1), (0, 1), (-1, 1), (-1, 0), (-1, -1), (0, -1), (1, -1))


def side(a, b):
    """The longer side of the way from a to b: the steps a walker takes where nothing stands in his way."""
    return max(abs(a[0] - b[0]), abs(a[1] - b[1]))


def ox_load(rules=None, fear=0, skirmish=True):
    """Dynamic stone load hauled per ox trip (`12.0` Vanilla F0, `8.0` Ascension F0)."""
    if rules is None and fear == 0 and skirmish:
        return float(OX_LOAD)
    return _PHYS.effective_delivery(
        VANILLA if rules is None else rules, _SCHEMA.RT_STONE, fear, skirmish
    )


def iron_load(rules=None, fear=0, skirmish=True):
    """Dynamic iron load hauled per iron fetcher trip (`1.5` Vanilla F0, `2.0` Ascension F0)."""
    if rules is None and fear == 0 and skirmish:
        return float(IRON_LOAD)
    return _PHYS.effective_delivery(
        VANILLA if rules is None else rules, _SCHEMA.RT_IRON, fear, skirmish
    )


def quarry_oxen_needed(dist, rules=None, fear=0, skirmish=True, *, quarries=1):
    """Dynamic integer ox tethers needed for a quarry cluster (`ceil(n_quarries * demand)`).

    Grounded in `UpdateQuarryWorker.cpp` 8-raw-block dispatch demand (`~1.196` ox/quarry at
    `d=30` in both Vanilla and Ascension -> 5 quarries need `ceil(5 * 1.196) = 6`, not `10`).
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
    return max(1, math.ceil(n_quarries * _PHYS.quarry_ox_ratio(dist, active, fear, skirmish)))


def wood(tiles, rules=None, fear=0):
    """Pieces of wood a woodcutter brings in a month from so many tiles away."""
    load = (
        WOOD_LOAD
        if rules is None and fear == 0
        else _PHYS.effective_delivery(VANILLA if rules is None else rules, _SCHEMA.RT_WOOD, fear)
    )
    return load * MONTH_TICKS / (WOOD_ROUND + WOOD_TILE * tiles)


def iron(tiles, rules=None, fear=0):
    """Pieces of iron a mine brings in a month: no more than it digs, however short the way."""
    if rules is None and fear == 0:
        return IRON_LOAD * MONTH_TICKS / max(IRON_ROUND, IRON_REST + IRON_TILE * tiles)
    active = VANILLA if rules is None else rules
    load = iron_load(active, fear)
    dig = 2 * IRON_ROUND if active.iron_double_pickup else IRON_ROUND
    return load * MONTH_TICKS / max(dig, IRON_REST + IRON_TILE * tiles)


def oxen(tiles, rules=None, fear=0, skirmish=True):
    """The ox tethers a quarry needs to have all of its stone fetched."""
    if rules is None and fear == 0 and skirmish:
        return STONE_A_MONTH * (OX_REST + OX_TILE * tiles) / (OX_LOAD * MONTH_TICKS)
    return _PHYS.quarry_ox_ratio(tiles, VANILLA if rules is None else rules, fear, skirmish)


def apples(tiles, rules=None, fear=0):
    """Pieces of fruit an apple farmer brings in a month from so many tiles away."""
    base = max(APPLES_FAR, APPLES_NEAR - APPLES_TILE * tiles)
    if rules is None and fear == 0:
        return base
    active = VANILLA if rules is None else rules
    scale = _PHYS.effective_delivery(active, _SCHEMA.RT_APPLE, fear) / 4.5
    return base * scale


def apples_begin(_tiles):
    """The ticks until the first apples of a new farm lie in her granary: its trees have to ripen, however near it stands."""
    return FIRST_APPLES


def oxen_for(tiles):
    """The ox tethers she builds for a quarry so far away: whole ones, the nearest number to what its stone needs. Where a
    load more is left lying than they fetch, one more comes (ai/run.py, with_oxen)."""
    return max(1, round(oxen(tiles)))


def iron_begins(tiles):
    """The ticks until the first iron of a new mine lies in her stockpile: a whole round of the mine and the way."""
    return IRON_ROUND + (IRON_REST + IRON_TILE * tiles) / 2


def stone_begins(tiles):
    """The ticks until the first stone of a new quarry lies in her stockpile: its first stone, an ox load, and the way."""
    return FIRST_STONE + OX_LOAD * MONTH_TICKS / STONE_A_MONTH + (OX_REST + OX_TILE * tiles) / 2


def from_the_start(a_month, begins, months, load):
    """The pieces a month a new workplace has brought into her store on the mean of its first `months`: its first `load` when it
    `begins`, one more each time it has made as many - on the mean half a load is still on its way when the time is over."""
    runs = months - begins / MONTH_TICKS
    return max(0.0, a_month * runs + load / 2) / months if runs >= 0 else 0.0


class Land:
    """The ground around her keep, from the bridge's place maps: rows of signs, "+" where the game lets a building
    stand with its corner. `low` is the tile of their first sign; `places` were asked for a building of
    STOCKPILE_SIDE tiles a side, `orchards` for an apple farm. `areas` are the numbers of the ground the tiles belong
    to and `joined` a tile her people walk on: a place on other ground than that one counts as closed. A row is kept
    as one number, a bit for a tile."""

    def __init__(self, low, places, orchards, ore=(), areas=None, joined=None):
        self.low, self.rows, self.width = low, len(places), max(map(len, places), default=0)
        self.places = [_bits(row) for row in places]
        self.orchards = [_bits(row) for row in orchards]
        if areas is not None and joined is not None:
            hers = areas[joined[1] - low[1]][joined[0] - low[0]]
            walked = [
                sum(1 << i for i, number in enumerate(row) if number == hers) for row in areas
            ]
            self.places = self.reached(self.places, walked, STOCKPILE_SIDE)
            self.orchards = self.reached(self.orchards, walked, FARM_SIDE)
        self.ore = self.rows_of(
            (x, y) for x, y in ore if 0 <= y - low[1] < self.rows and 0 <= x - low[0] < self.width
        )
        # the ground for her stockpile, her workshops and her houses: free, and no ore in it
        free = self.covered(self.places, STOCKPILE_SIDE)
        self.open = [free[j] & ~self.ore[j] for j in range(self.rows)]

    def reached(self, corners, walked, size):
        """The corners whose building has its middle on ground her people walk to."""
        half = size // 2
        beyond = walked[half:] + [0] * half
        return [row & (beyond[j] >> half) for j, row in enumerate(corners)]

    def covered(self, corners, size):
        """The tiles that lie under any building of this size whose corner is allowed."""
        rows = []
        for row in corners:
            for i in range(1, size):
                row |= corners[len(rows)] << i
            rows.append(row & ((1 << self.width) - 1))
        whole = [0] * self.rows
        for j, row in enumerate(rows):
            for i in range(j, min(self.rows, j + size)):
                whole[i] |= row
        return whole

    def share(self, corner, size, rows, around=0):
        """How much of a square of `size` tiles and `around` more on each side carries a bit in these rows: 0 to 1."""
        x, y = corner[0] - self.low[0] - around, corner[1] - self.low[1] - around
        width = size + 2 * around
        found = 0
        for j in range(max(0, y), min(self.rows, y + width)):
            row = rows[j] >> x if x >= 0 else rows[j] << -x
            found += (row & ((1 << width) - 1)).bit_count()
        return found / (width * width)

    def rows_of(self, tiles):
        """These tiles as rows of bits."""
        rows = [0] * self.rows
        for x, y in tiles:
            rows[y - self.low[1]] |= 1 << (x - self.low[0])
        return rows

    def within(self, tile, reach, rows):
        """How many tiles within `reach` of a tile carry a bit in these rows."""
        whole = 2 * reach + 1
        return round(self.share(tile, 1, rows, reach) * whole * whole)

    def corners(self, rows, step=1):
        """The corners these rows allow, every `step`th tile of them."""
        for j in range(0, len(rows), step):
            row = rows[j]
            for i in range(0, self.width, step):
                if row >> i & 1:
                    yield self.low[0] + i, self.low[1] + j


def _bits(row):
    return int("".join("1" if sign == "+" else "0" for sign in reversed(row)) or "0", 2)


def _cells(tiles, size=4):
    """[(tile in the middle, how many)] of tiles that lie together: ore is counted by the patch, not by the tile."""
    found = {}
    for x, y in tiles:
        key = (x // size, y // size)
        found[key] = found.get(key, 0) + 1
    return [((x * size + size // 2, y * size + size // 2), n) for (x, y), n in found.items()]


def near_her(tile, home, others, search=SEARCH):
    """Whether a store may stand there: within SEARCH tiles of her keep, and no other keep about as near."""
    off = side(tile, home)
    return off <= search and all(side(tile, other) >= FARTHER * off for other in others)


def unreached(tile, home, archers):
    """Whether archers at these places reach a store there no better than they reach her keep: it lies beyond their
    range, or at least no nearer to them than her keep does. `archers`: [(tile, range)] - the keeps of her enemies,
    where their archers stand (the plan Daniel approved on 25.12.2026: "kein feindlicher Schütze darf hinreichen")."""
    return all(
        math.dist(tile, at) > reach or math.dist(tile, at) >= math.dist(home, at)
        for at, reach in archers
    )


class Worth:
    """The gold a month a stockpile brings, for the trees, the ore and the prices of one match."""

    def __init__(self, trees, stone, ore, prices, worker, rules=None, fear=0):
        """`prices`: the gold a piece of "wood", "stone", "iron" and "fruit" is worth to her; `worker`: the gold a month
        one of her people brings elsewhere - what an ox tether costs her."""
        self.trees, self.stone, self.ore = list(trees), _cells(stone), _cells(ore)
        self.prices, self.worker = prices, worker
        self.rules, self.fear = rules, fear

    def of(self, corner):
        """(gold a month, that of the wood, of the iron, of the stone) for a stockpile with this corner."""
        middle = (corner[0] + STOCKPILE_SIDE // 2, corner[1] + STOCKPILE_SIDE // 2)
        ways = heapq.nsmallest(HUTS, (side(middle, tree) for tree in self.trees))
        from_trees = sum(wood(w, self.rules, self.fear) for w in ways) * self.prices["wood"]
        mines = (
            sum(n * iron(side(middle, at), self.rules, self.fear) for at, n in self.ore)
            / MINE_TILES
        )
        quarry = (
            STONE_A_MONTH
            if self.rules is None and self.fear == 0
            else _PHYS.quarry_stone_output(VANILLA if self.rules is None else self.rules, self.fear)
        ) * self.prices["stone"]
        stones = sum(
            n * max(0, quarry - self.worker * oxen(side(middle, at), self.rules, self.fear))
            for at, n in self.stone
        )
        parts = (from_trees, mines * self.prices["iron"], stones / QUARRY_TILES)
        return (sum(parts),) + parts


def apart(place, size, other, length):
    """True when a square of `size` tiles a side at `place` shares no tile with one of `length` at `other`."""
    return any(
        place[axis] + size <= other[axis] or other[axis] + length <= place[axis] for axis in (0, 1)
    )


def ring(granary):
    """(corner, tiles a side) of a granary with the ground its wall and its pits need (ai/brain/castle.py)."""
    return (granary[0] - WALLED, granary[1] - WALLED), GRANARY_SIDE + 2 * WALLED


def yard(stockpile):
    """(corner, tiles a side) of the ground around a stockpile that is kept for what works from it."""
    return (stockpile[0] - AROUND, stockpile[1] - AROUND), STOCKPILE_SIDE + 2 * AROUND


def farm_places(land, home, others):
    """Where farms can stand: on the game's own word, with no ore in the free ground around them - the game turns that
    into scrub (layout.py) -, and nearer to her keep than to any other."""
    return [
        place
        for place in land.corners(land.orchards, STEP)
        if near_her(place, home, others, MAPPED)
        and not land.share(place, FARM_SIDE, land.ore, FARM_SIDE)
    ]


def nearest_first(places, spot):
    """These places by their way to a spot. Sorted ring by ring: whoever asks needs the first few."""
    rest = [(side(place, spot), place) for place in places]
    for reach in RINGS + (None,):
        near = [way for way in rest if reach is None or way[0] <= reach]
        rest = [way for way in rest if reach is not None and way[0] > reach]
        yield from (place for _way, place in sorted(near))


def laid(granary, orchards, most=FARMS):
    """The farms she lays around a granary: the nearest place first, none over another one or the granary's ring."""
    got, kept = [], ring(granary)
    for place in nearest_first(orchards, granary):
        if apart(place, FARM_SIDE, *kept) and all(side(place, o) >= FARM_SIDE for o in got):
            got.append(place)
            if len(got) == most:
                break
    return got


def harvest(granary, orchards):
    """The apples a month the farms around a granary bring."""
    return sum(apples(side(farm, granary)) for farm in laid(granary, orchards))


def granary(land, orchards, home, others, kept=None, archers=()):
    """The corner for her granary, or None when no farm has a place in her reach: of the places whose farms bring
    NEARLY as many apples as the best ones' the nearest to her keep. `kept`: the yard of her stockpile, (corner, size);
    `archers`: whose reach it keeps out of (unreached).
    How much fertile ground lies around a place is counted first - what lies near counts once more for every one of the
    RINGS nearer, as the apples a farm brings fall with the way (apples) -, and only the likeliest places are laid out
    farm by farm."""
    if not orchards:
        return None
    fertile = land.rows_of(orchards)

    def around(place):
        return sum(land.within(place, reach, fertile) for reach in RINGS)

    places = [
        place
        for place in land.corners(land.places, STORE_STEP)
        if near_her(place, home, others)
        and unreached(place, home, archers)
        and (kept is None or apart(*ring(place), *kept))
    ]
    if not places:
        return None
    likely = sorted(places, key=lambda p: (-around(p), side(p, home), p))
    likely = likely[: max(LAID_OUT, len(likely) // 12)]
    likely = likely[:: max(1, len(likely) // LAID_OUT)]
    brings = {place: harvest(place, orchards) for place in likely}
    good = NEARLY * max(brings.values())
    return min(
        (place for place in likely if brings[place] >= good),
        key=lambda place: (side(place, home), -brings[place], place),
    )


def places_for_a_stockpile(land, worth, home, others, archers=()):
    """[(corner, gold a month there)] of every place one could stand: with ROOM around it, on no ore, nearer to her
    keep than to any other, and out of the reach of `archers` (unreached)."""
    return [
        (corner, worth.of(corner)[0])
        for corner in land.corners(land.places, STORE_STEP)
        if near_her(corner, home, others)
        and unreached(corner, home, archers)
        and land.share(corner, STOCKPILE_SIDE, land.open) == 1
        and land.share(corner, STOCKPILE_SIDE, land.open, AROUND) >= ROOM
    ]


def stockpile(places, now, home, worker=0, fields=(), store=None):
    """The corner her stockpile moves to, or None when no place brings BETTER gold a month more than the `now` of where
    it stands: of the places that bring NEARLY as much as the best one the nearest to her keep. It leaves the granary
    `store` its ground, and each of the `fields` in its yard is a farm less: the `worker` gold a month of its man."""
    found = []
    for corner, gold in places:
        kept = yard(corner)
        if store is None or apart(*kept, *ring(store)):
            lost = sum(1 for field in fields if not apart(*kept, field, FARM_SIDE))
            found.append((gold - worker * lost, corner))
    best = max(found, default=(0, None))[0]
    if best <= now + BETTER:
        return None
    good = now + NEARLY * (best - now)
    return min(
        (choice for choice in found if choice[0] >= good),
        key=lambda choice: (side(choice[1], home), -choice[0], choice[1]),
    )[1]


def quarter(land, home, keep_off=()):
    """The tile her houses are looked for around: of the eight spots QUARTER_OFF tiles from her keep the one with the
    most ground that nothing else needs. `keep_off`: [(corner, size)] of ground set aside."""
    taken = list(land.open)
    for (x, y), size in keep_off:
        left, right = max(0, x - land.low[0]), max(0, x - land.low[0] + size)
        for j in range(max(0, y - land.low[1]), min(land.rows, y - land.low[1] + size)):
            taken[j] &= ~(((1 << (right - left)) - 1) << left)

    def room(spot):
        return land.share(spot, 1, taken, QUARTER_OFF // 2)

    spots = [(home[0] + QUARTER_OFF * dx, home[1] + QUARTER_OFF * dy) for dx, dy in SIDES]
    return max(spots, key=lambda spot: (room(spot), -spots.index(spot)))


def divided(land, worth, today, home, others, stands=None, archers=()):
    """How the ground is divided: {"stockpile": its corner, "moves": whether that is another one than `today`, "gold":
    a month there, "before": a month at `today`, "granary": its corner or None, "fields": [corner], "quarter": tile}.
    `stands`: the corner of the granary she has already; `archers`: [(tile, range)] of the ones no store of hers shall
    come nearer to (unreached).
    Her granary and her stockpile can want the same ground. So it is reckoned both ways: the granary first and the
    stockpile around it, and the other way round. The second way has to bring BETTER gold more in all: her farms feed
    her from the first month on, and what her stockpile gains comes when the ore around it is dug."""
    now = worth.of(today)[0]
    orchards = farm_places(land, home, others)
    places = places_for_a_stockpile(land, worth, home, others, archers)

    def with_granary(store, spot):
        """(gold a month in all, stockpile, granary, fields) of one way to divide the ground."""
        kept = yard(spot or today)
        fields = laid(store, [p for p in orchards if apart(p, FARM_SIDE, *kept)]) if store else []
        fruit = sum(apples(side(field, store)) for field in fields) * worth.prices.get("fruit", 0)
        return worth.of(spot or today)[0] + fruit, spot, store, fields

    store = stands or granary(land, orchards, home, others, archers=archers)
    fields = laid(store, orchards) if store else []
    way = with_granary(store, stockpile(places, now, home, worth.worker, fields, store))
    first = stockpile(places, now, home)
    if first is not None and stands is None:
        kept = yard(first)
        left = [place for place in orchards if apart(place, FARM_SIDE, *kept)]
        other = with_granary(granary(land, left, home, others, kept, archers), first)
        if other[0] > way[0] + BETTER:
            way = other
    _gold, spot, store, fields = way
    taken = [yard(spot or today)] + [(field, FARM_SIDE) for field in fields]
    return {
        "stockpile": spot or today,
        "moves": spot is not None,
        "gold": worth.of(spot or today)[0],
        "before": now,
        "granary": store,
        "fields": fields,
        "quarter": quarter(land, home, taken + ([ring(store)] if store else [])),
    }


def beside_the_yard(stockpile, home, size):
    """The tile a building of `size` tiles a side is looked for around that fetches from her stockpile and does not
    belong into its yard - an inn: past the yard's edge on the side of her keep. An innkeeper carries his barrel at 32
    ticks a tile (belege/2026-12-25_eroeffnung/laufzeit_je_art.txt), half as fast as an ox with its stone."""
    middle = tuple(stockpile[axis] + STOCKPILE_SIDE // 2 for axis in (0, 1))
    far = side(middle, home)
    off = AROUND + STOCKPILE_SIDE // 2 + size
    if far <= off:
        return home
    return tuple(round(middle[axis] + off * (home[axis] - middle[axis]) / far) for axis in (0, 1))
