"""SamurAI's map of ways: how a unit walks from one place to another.

Daniel 25.12.2026: this map may well be what matters most. The old SamurAI had one, too: she could tell the very way of
every peasant beforehand and reckon back where he had come from. It counts for the attack most of all, but also for
defence, raids and the growth of the economy. And whoever thinks of the goal alone forgets that the ways to it can be
shut, lead elsewhere or lie under fire.

Five questions, answered from the game's own map of ways and the list of buildings:
  which tiles        Ways.way(kind, start, goal): the way tile by tile, or None - it cannot get there;
                     Ways.way(73, ..., climbs=True): that of assassins, over the walls where there is none on foot
  how long           Way.ticks, and Way.when: the tick at which it comes onto each tile (slopes and water counted);
                     Ways.march(...) for many who set out together: they hold each other up and arrive as a column
  how narrow         Ways.narrowest(way): the place where one gets on over the fewest tiles, and which they are;
                     Ways.narrowest(way, 10, detour=20): the one of at most 10 tiles where the way can be barred
  where in N ticks   Way.at(ticks) for a way she knows; Ways.fits(kind, trail, None, goals) says which goals the walk
                     of a unit that was seen may have, Ways.ahead(...) where it is then; Ways.onward(...) when no
                     goal is known; Ways.errands(...): the places a worker walks between
  where from         Ways.fits(kind, trail, places, None): the places it may have set out from

It decides nothing: whether to raid, to evade or to attack is army.py's and battle.py's business.

HOW. Between two places there are usually many ways of the same length, and the game always takes the same one. So this
file does not look for "a shortest way" but does what the game does, step for step (read in the game's code, addresses
at the functions below): it tries the straight course first; if that is blocked it spreads out from the start, in a
fixed order of directions, until it meets the goal, and walks back along the falling numbers. A soldier who is sent
by himself and not with a group spreads out over tiles where nobody stands (Ways.crowd): that is how SamurAI's own
soldiers walk (hands.py sends one after the other) and every recruit. So do all soldiers sent out while something
burns, around the fires too (Ways.fires), and the straight course is not taken then. A soldier who stands in a moat
wades along it and out of it, where the map has no steps (Ways._wet). Assassins who are sent together, with nobody else
among them, by a click on the land or to attack, look for a way on foot first and then for one over the walls
(Ways._over, Ways.steep); those whom hands.py sends to walk do not. The time is reckoned the same way: move by move, as
the game counts them, and picture by picture while an assassin climbs (Ways.hangs); what a soldier was doing when he
was sent says whether he runs (`state`). What came out against real walks stands in the reports of 25.12.2026 and, for
the climbs, of 27.12.2026 (DD-Berichte/SAI/belege/2026-12-25_karte-der-wege, 2026-12-27_klettern).

What a tile allows comes from the game too: one byte a tile, one bit for each of the eight steps off it. The bridge
writes it ("wegkarte"). Buildings that come and go between two readings are laid on the map from the list of buildings
(Ways.build), by the game's own rule for these bits (_link).

NOT in here: walls and moats built since the last reading and trees felled since then (no list names them), ladders at a
wall, and the moment a unit loses when a stranger crosses its way. Two who walk faster than any list tells: an innkeeper
whose inn runs dry, and a worker who was a fire watch before, he goes on running.

Fair play (docs/FAIRNESS.md): the map of ways follows from what anybody sees (F11). Pits and pitch are hidden in the
game, so they are dropped when the map is read (F12). The goal of a foreign soldier is not hers to read (R3): for him
use fits and onward, which know only where he was seen. A foreign worker's goal and workplace may be read (F13).
"""

import importlib.util
import os
import sys
from array import array
from bisect import bisect_right, insort
from copy import copy
from heapq import heappop, heappush
from itertools import count, islice


def _load_native():
    loader = sys.modules.get("samurai__loader") or sys.modules.get("ai._loader")
    if loader is None:
        path = os.path.join(
            os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "_loader.py"
        )
        if not os.path.isfile(path):
            return None
        spec = importlib.util.spec_from_file_location("samurai__loader", path)
        if spec is None or spec.loader is None:
            return None
        loader = importlib.util.module_from_spec(spec)
        sys.modules["samurai__loader"] = loader
        try:
            spec.loader.exec_module(loader)
        except BaseException:
            sys.modules.pop("samurai__loader", None)
            return None
    return loader.load_native()


_native = _load_native()

_WAY_IDS = count(1)
_WALL_TRANS = bytes(1 if b & 1 else 0 for b in range(256))
_MOAT_TRANS = bytes(1 if b & 0x40 else 0 for b in range(256))
_DIR_GRID = (7, 6, 5, 0, -1, 4, 1, 2, 3)  # (dx + 1) * 3 + (dy + 1) -> STEPS index

SIZE = 400  # source: the game's map is a diamond inside 400 x 400 tiles (row table at 0x023372F8)
WIDE = (
    SIZE + 4
)  # two closed tiles around it, so that nobody who looks around has to ask where the map ends
CELLS = WIDE * WIDE

# The eight steps, clockwise from north, as the bits of the game's map of ways count them.
STEPS = ((0, -1), (1, -1), (1, 0), (1, 1), (0, 1), (-1, 1), (-1, 0), (-1, -1))
OFF = tuple(dx + dy * WIDE for dx, dy in STEPS)
AROUND = (0, *OFF)
ORDER = (
    6,
    2,
    0,
    7,
    1,
    4,
    5,
    3,
)  # source: search 0x00497740 - west, east, north, NW, NE, south, SW, SE
LOOK = tuple(  # for each byte of the map of ways the steps it allows, in that order: (where to, 1 for a diagonal one)
    tuple((OFF[d], d % 2) for d in ORDER if bits >> d & 1) for bits in range(256)
)
CLOCKWISE = tuple(tuple(off for d, off in enumerate(OFF) if bits >> d & 1) for bits in range(256))
LONGEST = 800  # source: 0x00497740 spreads no further, and a plan of steps (0x004A97D0) has no room for more
WADES = 120  # source: 0x00498020 - so many steps a soldier in a moat looks around him

# What a tile is. source: the game's LogicLayer (OpenSHC Logic1.hpp)
SEA, STOCK, BORDER, ROCK, WALL, BUILT = 0x1, 0x2, 0x30, 0x80, 0x100, 0x400
STAIRS, TREE, RIVER, FORD, MERLON, LADDER = 0x800, 0x1000, 0x100000, 0x200000, 0x400000, 0x800000
HOPS, APPLE, DAIRY = 0x2000000, 0x4000000, 0x8000000
KEEP, MARSH, MOAT = 0x10000000, 0x20000000, 0x40000000
PITCH = 0x80000000 | 0x8
CLOSED = SEA | BORDER | ROCK | BUILT | TREE | RIVER | MERLON | HOPS | DAIRY | MOAT
LAID = STOCK | WALL | BUILT | HOPS | DAIRY | KEEP  # what a building puts on its tiles
SITE = (
    TREE | ROCK | WALL | STAIRS | MERLON | MOAT
)  # source: placeBuilding 0x005162D0 - what goes when one builds
CLIFF = 16  # source: 0x004999C0 - a step up or down of more than this is none
LEVEL = 8  # source: removeMoat 0x005113F0 - the height of a tile whose moat was filled in

# Building types. source: OpenSHC BuildingType.hpp
STOCKPILE, ARMOURY, GRANARY, ORCHARD, BRIDGE, SIEGE_TOWER, KEEP_DOOR = 10, 11, 19, 32, 49, 69, 73
PITS = {67, 68}  # killing pit, pitch ditch - hidden, F12
KEEPS, GATES, TOWERS = (
    {40, 41, 42},
    {45, 46},
    {74, 75, 76, 77, 78},
)  # keeps 43 and 44: in none of 135 maps and saves
CORNERS = {8, 9, 11, 34, 36, *range(40, 49), *range(70, 80), 106}
# source: DAT_BuildingDefinedData BuildingBlocksDiagonalPathing - nobody squeezes through between two of these
ROOF = {40: 64, 41: 92, 42: 190, SIEGE_TOWER: 118, 74: 296, 75: 148, 76: 180, 77: 192, 78: 192}
# source: getBuildingHeightForBuildingID 0x00409DB0 - how high above the ground one stands on a keep or a tower
RAISED = {STOCKPILE: 10, 45: 90, 46: 90}
# source: placeStockpile 0x00508540, placeGatehouseSmall 0x00507420 - these lift the ground itself in the map of ways;
# 90 was so in three saved matches of 25.12.2026 too (gates at height 98, the ground beside them at 8)
SIDE = {  # how many tiles a side the site of a building has; the parts of a keep's door (71 to 73) have one
    **dict.fromkeys((4, 10, 21, 48, 52, 62, 93, 100, 101), 2),
    **dict.fromkeys(
        (3, 7, 27, *range(30, 35), 47, 50, 54, 63, 65, 66, 69, 74, *range(80, 87), 92, 95, 97, 99),
        3,
    ),
    **dict.fromkeys((1, 5, 6, *range(11, 20), 28, 51, 70, 75, 87), 4),
    **dict.fromkeys(
        (
            8,
            9,
            22,
            *range(24, 27),
            46,
            49,
            53,
            *range(56, 60),
            76,
            88,
            91,
            94,
            98,
            103,
            104,
            106,
            107,
        ),
        5,
    ),
    **{
        20: 6,
        23: 6,
        35: 6,
        36: 6,
        77: 6,
        78: 6,
        79: 6,
        89: 6,
        40: 7,
        41: 7,
        45: 7,
        55: 7,
        37: 9,
        42: 11,
        38: 13,
    },
}
# source: getBuildingSizeForCommandBuildingType 0x004FA550, for parts and for what is left of a shot down tower (79, 86
# to 89: as large as the tower, and closed) the functions that place them. The 6922 buildings of 22 saved games have
# these sides, and the place in the list is the corner in the north-west (p32) - only a garden may have 2 or 4 tiles, a
# shrine 1 and a pond 6: the list does not tell which, the next reading does
OPEN_YARD = {
    51,
    53,
    59,
    KEEP_DOOR,
}  # source: placeOilsmelter, placeEngineersguild, placeTunnelersguild, measured
# (p6_grundriss.py) - no tile of these is closed
POSTS = {  # the closed tiles of a drawbridge, a camp and a parade ground
    **{
        BRIDGE: frozenset({(0, 0), (4, 0), (0, 4), (4, 4)}),
        55: frozenset({(3, 2), (2, 3), (3, 3), (4, 3), (3, 4)}),
    },
    **dict.fromkeys((56, 57, 58), frozenset({(2, 2)})),
}  # source: measured 25.12.2026 on 24 to 56 of each in 22 saved games
HOP_ROWS = [(x, y) for y in (2, 4, 6, 8) for x in range(3, 9)]
HOP_COLUMNS = [(x, y) for y in range(1, 9) for x in (4, 6, 8)]
APPLES = [(5, 1), (9, 1), (1, 5), (5, 5), (9, 5), (1, 9), (5, 9), (9, 9)]
FENCE = [
    (x, y)
    for y in range(10)
    for x in range(10)
    if {x, y} & {0, 9} and not {x, y} & {4, 5} and x + y > 2
]
FARMS = {  # type -> tiles a side of the land it clears, what is closed there besides the house, and where
    30: (9, 0, [()]),
    31: (9, HOPS, [HOP_ROWS, HOP_COLUMNS]),  # by turns, for each owner
    ORCHARD: (10, TREE | APPLE, [APPLES]),
    33: (10, DAIRY, [FENCE]),
}  # source: 0x004FA550, HopFarmProperty1, AppleFarmOffsets, DairyFarmLayouts; so it is with all 501 in 22 saved games.
# The game says 11 for an orchard, but SamurAI orders hers with 10: 20 old trees stand on in the eleventh row (p34)
TILES = {kind: side * side for kind, side in SIDE.items()}
TILES |= {66: 4, 101: 1, 31: 9 + len(HOP_ROWS), 33: 9 + len(FENCE)}
# how many tiles bear the number of a building at least: if fewer are known, a reading has cut it

# How a unit moves in a skirmish: unit type -> ticks it lets pass between two moves (the first one not counted).
# source: UNIT_MOVEMENT_SPEED_ARRAY, with the values the workers set themselves in a skirmish (Update<worker>)
DELAY = {
    **dict.fromkeys((1, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15, 17, 31, 32, 34, 53), 1),
    **dict.fromkeys((22, 24, 26, 28, 29, 30, 60, 70, 71, 72, 73, 74), 1),
    **dict.fromkeys((36, 58, 59, 75), 3),
    **{27: 4, 77: 5, 39: 6},
}
# source: UpdateInnkeeper - an innkeeper (36) hurries when his inn runs dry: 1 on his way to the stockpile below 201
# flagons, and back with the ale below 151, where he runs, too. How many it has no list tells
OTHERS = 2  # source: the same table - all who are not named above (woodcutter, smith, crossbowman, pikeman, monk ...)
# ... and how many parts of a step beyond the first it makes in one move when it runs. source: stateBasedSpeed in
# Update<unit>: a worker always (15, 53), a soldier on the march, some recruits and a slave at the moat; a soldier in
# any other state keeps the 0 of the moment when he stood still - sent off like that (hands.py) he walks
RUN = {**dict.fromkeys((5, 15, 22, 26, 29, 39, 53, 58, 60, 70, 71, 72), 1), 28: 2, 74: 2}
RECRUITS_RUN = {**dict.fromkeys((70, 71, 72, 73, 76), 1), 74: 2}
LOADED = {
    (15, 4),
    (15, 8),
}  # source: UpdateMiller - (type, state): with a sack on his shoulder a miller walks
# source: UnitState.hpp - the states of a soldier that make a difference here
MARCH, GATHER, SHIFT, DIG, FILL = 101, 105, 123, 124, 125
TIRES = {
    5,
    22,
    26,
    28,
    29,
    70,
    72,
}  # source: Update<unit> - these walk for a while after a steep climb
PARTS = 8  # source: processUnitMove 0x00578C40 - a step to the next tile, straight or diagonal, has eight parts
ENTERS = dict(zip(OFF, (5, 5, 4, 4, 4, 5, 5, 5), strict=True))
# source: the same with the table at +0x119CC of the unit properties - with which part of a step in each direction the
# unit counts as standing on the next tile; so it is with 3200 walking units in 22 saved games (p42_feldwechsel.py)

GROUND_ONLY = {28, 29, 39, 40, 41, 58, 59, 74, 77}
# source: ABLE_TO_CLIMB_TOWERS - knights, horse archers, ladder men and siege engines go on no wall and no tower
LARGE = {9, 39, 40, 41, 50, 51, 58, 59, 60, 61}
# source: field_0x7634 of the unit properties - oxen and siege engines cover 3 x 3 tiles and walk through the crowd
SOLDIERS = {5, *range(22, 31), 37, 55, *range(70, 78)}
# source: isSelectable in Update<unit> - these take orders; of all others the game's search asks nobody to step aside
CROWDED = 10  # source: 0x00497B80 - the search over free tiles looks at (tiles between + 4) squared, times this

ASSASSIN = 73
CLIMBS = 400  # source: 0x00498400 - so many steps the game looks for a way over the walls
HOOK = (
    (70, 92),
    (160, 124),
    (256, 156),
)  # for walls less high than the first number: the ticks until his hook holds
UP, REPEAT, LIFTS = (
    3,
    20,
    (*range(1, 10), 17, 18, 19, 20),
)  # then every 3 ticks a picture, and 13 of 20 lift him by one
REACHES = 35  # so far below the top he is there
START, SLIDES, LANDS = (
    36,
    4,
    31,
)  # down: the ticks on top, how far he slides in each, and how low he goes on walking
# source: UpdateAssassin 0x005744D0 with its pictures at 0x00B59870; so it was with 198 of the 201 climbs in SamurAI's
# recorded matches that were seen from the ground to the top (r27_aufnahmen.py)

WOODCUTTER = 3
WORK = {  # type of a worker -> (type of the building he fetches from, type of the building he brings to)
    **{4: (STOCKPILE, ARMOURY), 18: (STOCKPILE, ARMOURY), 19: (STOCKPILE, ARMOURY)},
    **{20: (STOCKPILE, ARMOURY), 21: (33, ARMOURY), 6: (None, GRANARY), 13: (None, GRANARY)},
    **{14: (None, GRANARY), 16: (STOCKPILE, GRANARY), 8: (21, STOCKPILE), 9: (None, STOCKPILE)},
    **{10: (None, STOCKPILE), 11: (None, STOCKPILE), 12: (None, STOCKPILE), 32: (None, STOCKPILE)},
    **{15: (STOCKPILE, STOCKPILE), 17: (STOCKPILE, STOCKPILE), 36: (STOCKPILE, None)},
    **{WOODCUTTER: (None, STOCKPILE), 7: (None, None), 31: (None, None)},
}  # source: Update<worker> and StorageBuildingTypeArray

BESIDE = 2  # source: the task of 25.12.2026: two tiles beside the reckoned way at most
NEAR = 8  # source: chosen here, and it only saves time - so far before and behind a narrow place _around looks first


def cell(tile):
    return (tile[1] + 2) * WIDE + tile[0] + 2


def tile_of(place):
    return place % WIDE - 2, place // WIDE - 2


def row(y):
    """The first and the last x of row y of the diamond; above and below the map the first is the larger one."""
    first = SIZE // 2 - 1 - y if y < SIZE // 2 else y - SIZE // 2
    return first, SIZE - 1 - first


def on_map(tile):
    first, last = row(tile[1])
    return first <= tile[0] <= last


def apart(a, b):
    """Tiles between two tiles, a diagonal step counting one."""
    return max(abs(a[0] - b[0]), abs(a[1] - b[1]))


class Way:
    """A way: `tiles` from the first to the last, `when` the tick after setting out at which the unit comes onto each,
    `ticks` the tick at which it stands on the last one; `gait` is how it moves (Ways._moves). `climbs`: {number of a
    tile of the way: (how many ticks an assassin hangs there, how many more until he goes on from the next one)}."""

    __slots__ = ("kind", "tiles", "when", "ticks", "gait")

    def __init__(self, kind, tiles, when, ticks, gait):
        self.kind, self.tiles, self.when, self.ticks, self.gait = kind, tiles, when, ticks, gait

    @property
    def climbs(self):
        return self.gait[-1]

    def at(self, ticks):
        """The tile it stands on so many ticks after setting out; the last one when it has arrived."""
        return self.tiles[bisect_right(self.when, max(0, ticks)) - 1]

    def beside(self, tile):
        """How many tiles off the way a tile lies, and the number of the way's tile nearest to it (the first such)."""
        x, y = tile
        off = [max(abs(to_x - x), abs(to_y - y)) for to_x, to_y in self.tiles]
        best = min(off)
        return best, off.index(best)


class Ways:
    """The map as a unit sees it: which steps lead off each tile, what lies there and how high. `tick` is that of the
    last reading of the whole map, None before the first - until then nobody gets anywhere it has not read."""

    def __init__(self):
        self.tick = None
        self.link = bytearray(CELLS)
        self.logic = (
            array("I", [BORDER]) * CELLS
        )  # closed like the border of the map where nothing was read yet
        self.height = bytearray(
            CELLS
        )  # one byte a tile in the game too: beyond 255 it starts again at 0
        self.number = array("H", bytes(2 * CELLS))  # the building that stands there ...
        self.kind = bytearray(CELLS)  # ... and its type
        self.stands = {}  # number of a building -> (type, its cells)
        self.owner = {}  # number of a building -> its owner, as far as the list of buildings has told
        self.passage = {}  # cell -> steps through a keep's door or an open gate, which the rule (_link) does not know
        self.taken = set()  # the cells where somebody stands (crowd)
        self.burns = False  # whether a building burns (build) ...
        self.afire = set()  # ... and the numbers of those that do
        self.flames = set()  # the cells that burn (fires)
        self.climbing = {}  # back -> (rev, link, logic, number, steep_link)
        self._steep_snap = None  # (rev, logic_snap, number_snap) shared across back=False/True
        self._wet_cache = {}  # back -> (rev, wet_link)
        self._rev = 0
        self._uid = next(_WAY_IDS)

    # ---- the map

    def read(self, text):
        """Take a map of ways as the bridge writes it (abzug/wegkarte.txt), the whole map or a rectangle of it, and
        return its tick. Line 1: "tick T x0=.. y0=.. x1=.. y1=..", then one line for each y with
        "steps:building:area:what it is:height:building type" for each x, steps and what-it-is in hex. Outside the
        diamond the bridge writes what lies there in memory: that is skipped."""
        lines = text.splitlines()
        head = lines[0].split()
        left, top, right, bottom = (int(part.split("=")[1]) for part in head[2:6])
        known, here, before = {}, {}, set()
        rim = [(x, y) for y in (top, bottom) for x in range(left, right + 1)]
        rim += [(x, y) for x in (left, right) for y in range(top, bottom + 1)]
        rim = {
            place: (self._lies(place), self.link[place]) for place in map(cell, filter(on_map, rim))
        }
        read_passages = []
        passage_dict = self.passage
        for y, line in enumerate(lines[1:], top):
            first, last = row(y)
            words = line.split()
            begin = max(first, left)
            words = words[begin - left : max(0, last - left + 1)]
            place = cell((begin, y))
            before.update(self.number[place : place + len(words)])
            for word in words:
                seen = known.get(word)
                if seen is None:
                    steps, number, _, what, high, kind = word.split(":")
                    number, kind = int(number), int(kind)
                    if kind in PITS:
                        number = kind = 0
                    seen = int(steps, 16), int(what, 16) & ~PITCH, int(high), kind, number
                    known[word] = seen
                self.link[place], self.logic[place], self.height[place], self.kind[place], n = seen
                self.number[place] = n
                if n:
                    here.setdefault(n, []).append(place)
                if place in passage_dict:
                    read_passages.append(place)
                place += 1
        for number in before | here.keys():
            old, cells = self.stands.pop(number, (0, ()))
            kind = self.kind[here[number][0]] if number in here else 0
            if kind != old:
                self._shut(cells)
            cells = {
                place for place in (*cells, *here.get(number, ())) if self.number[place] == number
            }
            if cells:
                self.stands[number] = kind or old, sorted(cells)
        for place in read_passages:
            if place in self.passage:
                more = self.link[place] & ~self._link(place)
                if more:
                    self.passage[place] = more
                else:
                    self.passage.pop(place, None)
        changed_rim = [
            place for place, was in rim.items() if (self._lies(place), self.link[place]) != was
        ]
        relink_outside = set()
        for place in changed_rim:
            blocked = bool(
                self.logic[place] & (CLOSED | MOAT | MERLON | BORDER)
                and not (self.logic[place] & FORD)
            )
            p_link = self.link[place]
            for d, off in enumerate(OFF):
                nbr = place + off
                nx, ny = tile_of(nbr)
                if on_map((nx, ny)) and not (left <= nx <= right and top <= ny <= bottom):
                    rev_bit = 1 << ((d + 4) % 8)
                    if nbr in self.passage and (self.passage[nbr] & rev_bit):
                        if blocked or not (p_link & (1 << d)):
                            rem = self.passage[nbr] & ~rev_bit
                            if rem:
                                self.passage[nbr] = rem
                            else:
                                self.passage.pop(nbr, None)
                    relink_outside.add(nbr)
        for nbr in relink_outside:
            self._relink(nbr)  # from there steps lead into the rectangle, or no longer do
        self._passages(here)
        self.climbing.clear()
        self._steep_snap = None
        self._wet_cache.clear()
        self._rev += 1
        tick = int(head[1])
        if max(left, top) <= 0 and min(right, bottom) >= SIZE - 1:
            self.tick = tick
        return tick

    def _lies(self, place):
        """All that the steps of the tiles around a cell depend on."""
        return self.logic[place], self.height[place], self.kind[place]

    def _shut(self, cells):
        """Forget the passages of a building that is gone or closed."""
        for place in cells:
            self.passage.pop(place, None)
            for d, off in enumerate(OFF):
                nbr = place + off
                if nbr in self.passage:
                    rem = self.passage[nbr] & ~(1 << (d + 4) % 8)
                    if rem:
                        self.passage[nbr] = rem
                    else:
                        self.passage.pop(nbr, None)

    def _relink(self, place):
        new_bits = self._link(place) | self.passage.get(place, 0)
        if self.link[place] != new_bits:
            self.link[place] = new_bits
            self._rev += 1

    def _passages(self, numbers):
        """Note the steps through keep doors, open gates, drawbridges, and siege towers: the map of
        the game has them, the rule does not."""
        for number in numbers:
            if number not in self.stands:
                continue
            kind, cells = self.stands[number]
            if kind in KEEPS or kind in GATES or kind in (BRIDGE, SIEGE_TOWER):
                for place in {c + off for c in cells for off in AROUND}:
                    more = self.link[place] & ~self._link(place)
                    if more:
                        self.passage[place] = more
                    else:
                        self.passage.pop(place, None)

    def build(self, table):
        """Bring the map in line with the bridge's list of every building (ai/record/tables.py: "columns" and "rows").
        Returns the numbers of the buildings laid on the map and of those taken off it. A gate built since the last
        reading stays closed until the next."""
        columns = table["columns"]
        at = [columns.index(name) for name in ("number", "type", "x", "y", "owner")]
        fire = columns.index("fire") if "fire" in columns else None
        lit = [] if fire is None else [line for line in table["rows"] if line[fire] > 0]
        new_afire = {line[at[0]] for line in lit}
        afire_changed = new_afire != self.afire
        self.afire = new_afire
        self.burns = bool(self.afire)
        now, changed = {}, set()
        for line in table["rows"]:
            number, kind, x, y, owner = (line[i] for i in at)
            if kind not in PITS and on_map((x, y)):
                now[number] = kind, (x, y), owner
        gone = []
        for number, (kind, cells) in list(self.stands.items()):
            same = now.get(number, ())[:2] == (
                kind,
                tile_of(cells[0]),
            )  # numbers are given out again
            if not same or len(cells) < TILES.get(kind, 1):
                gone.append(number)
                changed.update(self._take_off(number))
        new = [number for number in now if number not in self.stands]
        for number in new:
            kind, corner, owner = now[number]
            turn = (
                sum(n in self.stands and now[n][::2] == (kind, owner) for n in now)
                if kind in FARMS
                else 0
            )
            changed.update(self._lay(number, kind, corner, turn))
        for (
            kind,
            corner,
            _,
        ) in now.values():  # of old ones too: the keep behind a door may have been laid anew
            self._doors(kind, corner)
        new_owner = {number: owner for number, (_, _, owner) in now.items()}
        owner_changed = new_owner != self.owner
        self.owner = new_owner
        for place in {c + off for c in changed for off in AROUND}:
            self._relink(place)
        if changed or new or gone or owner_changed or afire_changed:
            self.climbing.clear()
            self._steep_snap = None
            self._wet_cache.clear()
            self._rev += 1
        return new, gone

    def crowd(self, table):
        """Take from the bridge's list of every unit (ai/record/tables.py) where somebody stands."""
        at = [table["columns"].index(name) for name in ("type", "x", "y")]
        self.taken = set()
        for line in table["rows"]:
            kind, x, y = (line[i] for i in at)
            self.taken.update(cell((x, y)) + off for off in (AROUND if kind in LARGE else (0,)))

    def fires(self, text):
        """Take from the bridge which tiles burn (abzug/feuer.txt: a heading, then "x y" for each). Whoever goes around
        people goes around these, too, and while something burns that is every soldier. The list of buildings (build)
        names no fire on open ground. source: recountActiveFires 0x00401620, which marks them as if somebody stood
        there"""
        new_flames = {cell(tuple(map(int, line.split()))) for line in text.splitlines()[1:]}
        if new_flames != self.flames:
            self.flames = new_flames
            self._rev += 1

    def _take_off(self, number):
        """Take a building off the map, and return its cells. source: clearBuildingFromTerrain 0x00515A20"""
        kind, cells = self.stands.pop(number)
        for place in cells:
            self.logic[place] &= ~LAID
            if kind == BRIDGE and not self.height[place]:
                self.logic[place] |= MOAT  # it is open again
            self.height[place] = (self.height[place] - RAISED.get(kind, 0)) & 0xFF
            self.kind[place] = self.number[place] = 0
        self._shut(cells)
        if kind == ORCHARD:  # its trees go with it, though they bear no number
            land = _site(tile_of(cells[0]), FARMS[kind][0])
            trees = [land[spot] for spot in land.keys() & APPLES if self.logic[land[spot]] & APPLE]
            for place in trees:
                self.logic[place] &= ~(TREE | APPLE)
            cells = cells + trees
        return cells

    def _lay(self, number, kind, corner, turn):
        """Lay a building on the map, and return the cells it changes. What it does to them is what place<building> in
        the game does: it levels them, too. `turn`: how many farms of this kind its owner has already."""
        side = SIDE.get(kind, 1)
        site = _site(corner, side)
        ground = [
            self.height[place] for place in site.values() if not self.logic[place] & WALL
        ] or [0]
        level = ((min(ground) + max(ground)) // 2 + RAISED.get(kind, 0)) & 0xFF
        for spot, place in site.items():
            if kind == STOCKPILE:
                what = STOCK | WALL | BUILT
            elif (
                kind in KEEPS or kind == SIEGE_TOWER or (kind in TOWERS and {*spot} - {0, side - 1})
            ):
                what = KEEP
            elif kind in GATES:
                what = WALL
            elif kind in OPEN_YARD or spot not in POSTS.get(kind, {spot}):
                what = 0
            else:
                what = BUILT
            self.logic[place] = self.logic[place] & ~(SITE | LAID) | what
            self.number[place], self.kind[place] = number, kind
            if kind != BRIDGE:  # below it lies the moat, at height 0
                self.height[place] = level
        cells = [*site.values()]
        blocked = [place for place in cells if self.logic[place] & (WALL | BUILT | KEEP | CLOSED)]
        if blocked:
            self._shut(blocked)
        self.stands[number] = kind, cells
        if kind not in FARMS:
            return cells
        far, what, forms = FARMS[kind]
        land = _site(corner, far)
        for spot in land.keys() - site.keys():  # source: placeBuilding 0x005162D0
            self.logic[land[spot]] &= ~SITE
        for spot in land.keys() & forms[turn % len(forms)]:
            self.logic[land[spot]] |= what
            if kind != ORCHARD:
                self.number[land[spot]], self.kind[land[spot]] = number, kind
                cells.append(land[spot])
        return [*land.values()]

    def _doors(self, kind, corner):
        """Note the steps at any height through the door of a keep (source: 0x0049A1C0) and over a siege tower that has
        come to a wall, in the middle of its four sides (source: linkPlacedSiegeTowerPathLinkage)."""
        for d in (0, 2, 4, 6):
            if kind == KEEP_DOOR and self.kind[cell(corner) + OFF[d]] in KEEPS:
                out = cell(corner)
            elif kind == SIEGE_TOWER:
                out = cell(corner) + OFF[3] - 2 * OFF[d]
            else:
                continue
            inside = out + OFF[d]
            self.passage[out] = self.passage.get(out, 0) | 1 << d
            self.passage[inside] = self.passage.get(inside, 0) | 1 << (d + 4) % 8

    def _link(self, place):
        """The steps that lead off a tile, by the game's rule. source: computePathLinkageAtTile 0x004999C0. Checked
        against the game's own layer in 22 saved games and 113 maps, 10.8 million tiles (p27): the same but for keep
        doors, gate passages and a few places the game has not reckoned anew since something changed there. A wall's
        damage is not in the map of ways: from one shot half down the game takes away the steps, this rule does not."""
        logic, height = self.logic, self.height
        what, high = logic[place], height[place] + ROOF.get(self.kind[place], 0)
        keep = wall = stair = ground = tower = False
        if not what & LADDER:
            if what & KEEP:
                keep = tower = True
            elif what & (STOCK | FORD):
                ground = True
            elif what & STAIRS:
                stair = True
            elif what & MERLON:
                return 0
            elif what & WALL:
                wall, tower = True, self.kind[place] != 0
            elif what & CLOSED:
                return 0
            else:
                ground = True
        steps = shut = 0
        near = []
        for d, off in enumerate(OFF):
            other = place + off
            lies = logic[other]
            near.append(lies)
            bit = 1 << d
            if not lies & FORD:
                if lies & STAIRS:
                    if keep:
                        continue
                elif lies & STOCK:
                    if keep or lies & BUILT:
                        continue
                elif lies & BUILT:
                    if self.kind[other] in CORNERS:
                        shut |= bit
                    continue
                elif lies & KEEP:
                    shut |= bit
                elif lies & MERLON:
                    shut |= bit
                    continue
                elif lies & WALL:
                    shut |= bit
                elif lies & BORDER:
                    shut |= bit
                    continue
                elif lies & CLOSED:
                    continue
            if lies & KEEP:
                if not keep and not wall:
                    continue
            elif lies & WALL and (tower or ((wall or stair) and self.kind[other])):
                pass
            elif abs(height[other] - high) > CLIFF:
                continue
            steps |= bit
        for slant, one, two in ((1, 0, 2), (7, 0, 6), (3, 4, 2), (5, 4, 6)):
            if ground:  # no squeezing through between two corners
                closed = (
                    shut >> one & 1 and shut >> two & 1 and not (steps >> one | steps >> two) & 1
                )
            else:
                closed = (
                    near[one] & (KEEP | WALL)
                    and near[two] & (KEEP | WALL)
                    and not near[slant] & (KEEP | WALL | STOCK)
                    and not (near[one] | near[two]) & STAIRS
                )
            if closed:
                steps &= ~(1 << slant)
        return steps

    def filled(self, cells):
        """A copy of the map on which these cells of a moat are land again, low and level. source: removeMoat 0x005113F0"""
        new = copy(self)
        new.link, new.logic, new.height = self.link[:], self.logic[:], self.height[:]
        new.passage = dict(self.passage)
        new.climbing, new._steep_snap, new._wet_cache = {}, None, {}
        new._uid = next(_WAY_IDS)
        new._rev = self._rev + 1
        for place in cells:
            new.logic[place] &= ~MOAT
            new.height[place] = LEVEL
            if not (new.logic[place] & (KEEP | WALL)) and new.kind[place] not in (
                KEEP_DOOR,
                SIEGE_TOWER,
            ):
                new.passage.pop(place, None)
        for place in {place + off for place in cells for off in AROUND}:
            new._relink(place)
        return new

    # ---- the way

    def way(
        self,
        kind,
        start,
        goal,
        group=(),
        team=None,
        closed=(),
        alone=False,
        state=MARCH,
        climbs=False,
    ):
        """The way a unit of type `kind` takes from one tile to another, or None: it cannot get there. `start` may be
        the tile the list of units names; is `goal` one, ask for footing(goal, start).
        `group`: the types of the units it is sent with - in a mixed group all keep the pace of the slowest.
        `team`: the places on its side (its owner and his allies). The gates of all others are closed to it, open or
        not, unless there is another way in; without `team` every open gate counts as a way.
        `closed`: tiles to take for blocked - to see what is left when a place is held or built up.
        `alone`: a soldier who is sent by himself, not with a group (all of SamurAI's own walks, hands.py): he goes
        around those who stand in his way (crowd). Workers and siege engines never do.
        `state`: the unit's state in the list of units. A soldier sent alone keeps his while he walks, and he runs only
        on the march (101); a recruit (105) no slope slows down; who goes to dig a moat (124) wades through what is dug
        already. Of the workers it makes a difference to a miller: he walks when he is loaded (4 and 8).
        `climbs`: assassins who are sent with nobody but assassins, by a click on the land or to attack - those whom
        hands.py sends to walk go one by one, and so they plan no climb. Where the game finds no way on foot they go
        over the walls. The gates of all but `team` shut before they get there: at one that stood open when they set
        out they climb the gatehouse, but where a drawbridge goes up they get no further, and that is no way. Their way
        when it is shut from the first is the one with its tiles in `closed`. The first of them who is sent may stand
        still, and goes when he is told again (_over)."""
        return self.ways(kind, start, (goal,), group, team, closed, alone, state, climbs)[goal]

    def ways(
        self,
        kind,
        start,
        goals,
        group=(),
        team=None,
        closed=(),
        alone=False,
        state=MARCH,
        climbs=False,
        *,
        _shut_cells=None,
    ):
        """{goal: way or None} to several goals; one search does for all of them."""
        climbs = climbs and {kind, *group} == {ASSASSIN}
        found = self._courses(
            kind, start, goals, team, closed, alone, state, climbs, _shut_cells=_shut_cells
        )
        link = self._once_shut(team) if climbs else None
        return {
            goal: cells and self._timed(kind, cells, group, state, link)
            for goal, cells in found.items()
        }

    def _courses(
        self,
        kind,
        start,
        goals,
        team=None,
        closed=(),
        alone=False,
        state=MARCH,
        climbs=False,
        *,
        _shut_cells=None,
    ):
        """{goal: the cells of the way to it, or None}."""
        found = dict.fromkeys(goals)
        if not on_map(start):
            return found
        if self.footing(start, start, kind) != start:
            closed_list = closed if _shut_cells is not None else [*closed]
            for side in {self.footing(start, goal) for goal in found}:
                there = [goal for goal in found if self.footing(start, goal) == side]
                found.update(
                    self._courses(
                        kind,
                        side,
                        there,
                        team,
                        closed_list,
                        alone,
                        state,
                        climbs,
                        _shut_cells=_shut_cells,
                    )
                )
            return found
        a = cell(start)
        if _shut_cells is not None:
            shut, shut_arr = _shut_cells
        else:
            shut = {(y + 2) * WIDE + x + 2 for x, y in closed} if closed else set()
            shut_arr = None
        # source: setDestinationForUnit 0x0053D3D0, and Update<unit> when the game itself sends him to dig
        wades = kind in SOLDIERS and (self.logic[a] & MOAT or (state == DIG and not alone))
        around = {}
        for goal in found:
            z = cell(goal) if on_map(goal) else None
            if z is None or z in shut or (kind in GROUND_ONLY and self.logic[z] & (KEEP | WALL)):
                continue  # source: setDestinationForUnit 0x0053D3D0 refuses the order
            found[goal] = None if wades or climbs else self._straight(a, z, shut)
            if found[goal] is None:
                around[z] = goal
        if around and climbs:
            met = self._over(a, around.keys(), shut)
            found.update((goal, met.get(z)) for z, goal in around.items())
            return found
        if around:
            met = {}
            afire = self.burns or self.flames
            use_native_spread = _native is not None and _native.enabled()
            if (alone or wades or state in (GATHER, FILL) or afire) and kind in SOLDIERS:
                most = {z: (apart(start, goal) + 4) ** 2 * CROWDED for z, goal in around.items()}
                shut_full = shut | self.taken | self.flames
                nat_met = (
                    _native.ways_spread_paths(
                        self.link, a, around.keys(), shut=shut_full, most=most, far=CELLS
                    )
                    if use_native_spread
                    else None
                )
                met = (
                    nat_met
                    if nat_met is not None
                    else self._spread(a, around, shut_full, most=most, far=CELLS)[1]
                )
            left = around.keys() - met.keys()
            if left and wades:
                left = self._ashore(a, left)
            if left and wades:
                met.update(self._evenly(a, left, shut, self._wet(), self._wet(back=True), WADES))
            elif left:
                nat_shut = shut_arr if shut_arr is not None else shut
                nat_met = (
                    _native.ways_spread_paths(self.link, a, left, shut=nat_shut, far=LONGEST)
                    if use_native_spread
                    else None
                )
                met.update(nat_met if nat_met is not None else self._spread(a, left, shut)[1])
            up = {z for z, cells in met.items() if cells and any(map(self._up, cells))}
            if up and kind in GROUND_ONLY:
                below = self._evenly(a, up, shut | self._tops(), self.link, self.link)
                if len(below) < len(up):  # over the wall after all, and then through the crowd
                    rem_up = up - below.keys()
                    nat_shut = shut_arr if shut_arr is not None else shut
                    nat_met = (
                        _native.ways_spread_paths(self.link, a, rem_up, shut=nat_shut, far=LONGEST)
                        if use_native_spread
                        else None
                    )
                    met.update(nat_met if nat_met is not None else self._spread(a, rem_up, shut)[1])
                met.update(below)
            for z, cells in met.items():
                found[around[z]] = cells
        if team is not None:
            link = self._wet() if wades else self.link
            found.update(dict.fromkeys(self._locked(a, found, shut, self._barred(team), link)))
        return found

    def footing(self, tile, toward, kind=None):
        """The tile where a unit stands that the list of units names on `tile`. While it makes a slanting step the list
        names at times the tile at the corner (6 of 1000 walking units in five recorded matches), and there a tree or a
        house may stand: then it is on one of the open tiles beside it, here the one nearest to `toward`. Only a soldier
        (`kind`) may stand in a moat."""
        place = cell(tile)
        if self.link[place] or not self.logic[place] & CLOSED:
            return tile
        if kind in SOLDIERS and self.logic[place] & MOAT:
            return tile
        sides = [tile_of(place + off) for off in OFF[::2] if self.link[place + off]]
        return min(sides, key=lambda side: apart(side, toward), default=tile)

    def nearest(self, kind, start, goals, **how):
        """The way to the goal that is reached first, or None when none of them can be reached. `how`: what way() may
        be told besides (group, team, closed, alone, state, climbs)."""
        found = self.ways(kind, start, goals, **how).values()
        return min(filter(None, found), key=lambda way: way.ticks, default=None)

    def reachable(self, start, goals, team=None):
        """The subset of `goals` reachable on foot by a soldier (e.g. ARAB_ARCHER) from `start`,
        respecting foreign gates, engine path numbering (`LONGEST`), and backtracking (`_back`)."""
        goals = list(goals)
        if not goals or not on_map(start):
            return set()
        if self.footing(start, start, 70) != start:
            found, by_side = set(), {}
            for goal in goals:
                by_side.setdefault(self.footing(start, goal), []).append(goal)
            for side, there in by_side.items():
                if side != start:
                    found.update(self.reachable(side, there, team=team))
            return found
        a = cell(start)
        if self.logic[a] & MOAT:
            courses = self._courses(70, start, goals, team=team)
            return {goal for goal, cells in courses.items() if cells is not None}
        wanted = {}
        for goal in goals:
            if on_map(goal):
                wanted.setdefault(cell(goal), []).append(goal)
        if not wanted:
            return set()
        barred = self._barred(team) if team is not None else None
        if _native is not None and _native.enabled():
            goal_cells = list(wanted.keys())
            has_fire = bool(self.burns or self.flames)
            shut = (self.taken | self.flames) if has_fire else ()
            flags = _native.ways_reachable(
                self.link, barred, a, goal_cells, has_fire=has_fire, shut=shut
            )
            if flags is not None:
                return {
                    g
                    for flag, goal_list in zip(flags, wanted.values(), strict=True)
                    if flag
                    for g in goal_list
                }
        link = _less(self.link, barred) if barred else self.link
        found, remaining = set(), {}
        sx, sy = start
        off_tbl, dir_grid = OFF, _DIR_GRID
        can_straight = not (self.burns or self.flames)
        for z, goal_list in wanted.items():
            if z == a:
                found.update(goal_list)
                continue
            ok = False
            if can_straight:
                gx, gy = goal_list[0]
                cur, x, y, steps_cost = a, sx, sy, 1
                ok = True
                while cur != z:
                    dx = (gx > x) - (gx < x)
                    dy = (gy > y) - (gy < y)
                    d = dir_grid[(dx + 1) * 3 + (dy + 1)]
                    if not (link[cur] >> d & 1):
                        ok = False
                        break
                    steps_cost += 1 + (d & 1)
                    if steps_cost >= LONGEST:
                        ok = False
                        break
                    cur += off_tbl[d]
                    x += dx
                    y += dy
            if ok:
                found.update(goal_list)
            elif (
                link[z + off_tbl[0]] & 16
                or link[z + off_tbl[1]] & 32
                or link[z + off_tbl[2]] & 64
                or link[z + off_tbl[3]] & 128
                or link[z + off_tbl[4]] & 1
                or link[z + off_tbl[5]] & 2
                or link[z + off_tbl[6]] & 4
                or link[z + off_tbl[7]] & 8
            ):
                remaining[z] = goal_list
        if not remaining:
            return found
        back = _less(self.link, barred) if barred else None
        met = {}
        if self.burns or self.flames:
            most = {
                z: (apart(start, goal_list[0]) + 4) ** 2 * CROWDED
                for z, goal_list in remaining.items()
            }
            met = self._spread(
                a, remaining, self.taken | self.flames, link=link, most=most, far=CELLS, back=back
            )[1]
        left = {z: gl for z, gl in remaining.items() if z not in met}
        if left:
            met.update(self._spread(a, left, (), link=link, back=back)[1])
        for z, cells in met.items():
            if cells is not None:
                found.update(remaining[z])
        return found

    def _straight(self, a, z, shut=()):
        """The straight course: diagonal until it is in line with the goal, then straight on. None where a step of it
        is not allowed, and while something burns: then the game asks for tiles where nobody stands, and on the first
        one the unit stands itself. source: 0x0049A370"""
        if self.burns or self.flames:
            return None
        (x, y), (to_x, to_y) = tile_of(a), tile_of(z)
        cells = [a]
        while a != z:
            dx, dy = (to_x > x) - (to_x < x), (to_y > y) - (to_y < y)
            d = STEPS.index((dx, dy))
            if not self.link[a] >> d & 1 or a + OFF[d] in shut:
                return None
            a, x, y = a + OFF[d], x + dx, y + dy
            cells.append(a)
        return cells

    def _spread(
        self, a, goals=(), shut=(), link=None, most=None, far=LONGEST, back=None, lost=None
    ):
        """Spread out from cell `a` over the map until every goal is met: (the number of each cell, {goal: cells of the
        way to it}). A step costs one, a diagonal one two; a cell keeps the first number it gets, though a later one
        could be lower - that is what makes the game's ways its own. `most`: how many cells may be looked at before
        each goal is; `far`: up to which number it goes; `back`: the steps to come back along, if others than `link`;
        `lost`: a list for the cells where a way back ends.
        source: 0x00497740, around those who stand there 0x00497B80"""
        link, look = link or self.link, LOOK
        spread = [0] * CELLS
        for place in shut:
            spread[place] = -1
        spread[a] = 1
        line, found, left = [a], {}, set(goals)
        add = line.append
        for order, place in enumerate(islice(line, max(most.values()) if most else None)):
            if place in left:  # back at once: the game knows no cell it would number after this one
                if not most or order < most[place]:
                    found[place] = self._back(spread, a, place, back, lost)
                left.discard(place)
                if not left:
                    break
            number = spread[place] + 1
            if number >= far:
                break
            for off, slant in look[link[place]]:
                other = place + off
                if not spread[other]:
                    spread[other] = number + slant
                    add(other)
        return spread, found

    def _back(self, spread, a, z, link=None, lost=None):
        """From cell `z` back to `a` along falling numbers: of the steps the tile allows, clockwise from north, each
        that lies lower than the one before it, by one or two; the last such one is taken. Where there is none (that
        cell goes into the list `lost`) the game drops the order. source: 0x004A97D0"""
        link = link or self.link
        cells, place = [z], z
        while place != a:
            best, number = None, spread[place]
            for off in CLOCKWISE[link[place]]:
                if 0 < spread[place + off] < number <= spread[place + off] + 2:
                    best, number = place + off, spread[place + off]
            if best is None and lost is not None:
                lost.append(place)
            if best is None or len(cells) > LONGEST:
                return None
            place = best
            cells.append(place)
        cells.reverse()
        return cells

    def _over(self, a, goals, shut):
        """{goal: cells of the way} of assassins who climb: on foot where the game finds such a way among as many tiles
        as it looks at for one around those who stand there - however long it is -, and else over the walls, where
        every step counts one, a climb too. source: 0x004A9B20 with allAssassinsUnk set, 0x00498400
        Its way back may end where only a step onto a tile leads and none back, as on a merlon that was built beside a
        wall: then the game drops the order, but takes that step away, and the next one who is sent gets there. It is
        his way this gives."""
        most = {z: (apart(tile_of(a), tile_of(z)) + 4) ** 2 * CROWDED for z in goals}
        link, copied, met, left = self.link, False, {}, {*goals}
        while left:
            back, lost = self.steep(True, link if copied else None), []
            found = self._spread(a, left, shut, link, most, back=back, lost=lost)[1]
            if found.keys() != left:
                left -= found.keys()
                found.update(
                    self._evenly(
                        a,
                        left,
                        shut,
                        self.steep(False, link if copied else None),
                        back,
                        CLIMBS,
                        lost,
                    )
                )
            met.update(found)
            left = {z for z, cells in found.items() if not cells}
            if not lost:
                break
            if not copied:
                link, copied = self.link[:], True
            if not any([self._mend(link, place) for place in lost]):
                break
        return met

    def _mend(self, link, place):
        """Take the steps of `link` away that lead onto a cell and not back, but for those from closed tiles, as the
        game does where its way back has ended: whether there were any. source: 0x004A97D0, 0x00499DC0 - this one adds
        steps, too, where one leads off the cell only; of 3,300 ways none ended at such a one (k8_verloren.py)"""
        found = False
        for d, off in enumerate(OFF):
            other, onto = place + off, 1 << (d + 4) % 8
            if link[other] & onto and not link[place] >> d & 1 and not self.logic[other] & CLOSED:
                link[other], found = link[other] & ~onto, True
        return found

    def steep(self, back=False, link=None):
        """The map of ways (link) with the steps besides that an assassin plans who climbs: up every wall straight
        beside him, however high it stands, unless there is a merlon on it, and down again; onto no gatehouse and no
        tower - there he gets from the wall beside it. `back`: those by which the game follows his way back from its
        end; there it does not ask what closes a tile. `link`: the steps on foot, if others than the map's.
        source: 0x00498400, 0x004A97D0"""
        src = self.link if link is None else link
        logic, number, rev = self.logic, self.number, self._rev
        kept = self.climbing.get(back)
        if (
            kept is not None
            and kept[0] == rev
            and kept[1] == src
            and kept[2] == logic
            and kept[3] == number
        ):
            return kept[4][:]
        out = src[:]
        if WALL:
            if sys.byteorder == "little" and WALL == 0x100:
                wall_bytes = bytes(memoryview(logic).cast("B")[1::4]).translate(_WALL_TRANS)
                tops, find = [], wall_bytes.find
                pos = find(1)
                while pos != -1:
                    if not number[pos]:
                        tops.append(pos)
                    pos = find(1, pos + 1)
            else:
                tops = [
                    place for place, what in enumerate(logic) if what & WALL and not number[place]
                ]
            for top in tops:
                for d in (0, 2, 4, 6):
                    foot = top + OFF[d]
                    if logic[foot] & WALL or number[foot]:
                        continue
                    if back or not logic[foot] & CLOSED:
                        out[top] |= 1 << d
                    if back or not logic[top] & CLOSED and not logic[foot] & MOAT:
                        out[foot] |= 1 << (d + 4) % 8
        snap = self._steep_snap
        if snap is None or snap[0] != rev or snap[1] != logic or snap[2] != number:
            snap = (rev, logic[:], number[:])
            self._steep_snap = snap
        self.climbing[back] = (rev, src[:], snap[1], snap[2], out[:])
        return out

    def hangs(self, one, two):
        """How long an assassin takes from cell `one` to cell `two` beside it where no step leads and one of them is a
        wall: (the ticks he hangs at the first, the ticks from then on until he walks on from the second), or None: he
        does not climb there. While he throws his hook and climbs up he stands on the tile at the foot, and on the
        lower one while he slides down. He asks for neither direction nor building when he gets there: so he climbs a
        gate that shuts before him. From a moat nobody climbs. source: 0x00497280, UpdateAssassin 0x005744D0"""
        lies, rise = self.logic[two], self.height[two] - self.height[one]
        if lies & CLOSED or self.logic[one] & MOAT or not (lies ^ self.logic[one]) & WALL:
            return None
        if not lies & WALL:
            return START, max(1, (-rise - LANDS) // SLIDES + 1)
        rounds, more = divmod(max(1, rise - REACHES), len(LIFTS))
        pictures = REPEAT * rounds + (LIFTS[more - 1] if more else 0)
        return next(ticks for high, ticks in HOOK if rise < high) + UP * pictures, 0

    def _once_shut(self, team):
        """The steps that are left when the gates of all places but those of `team` are shut, their drawbridges up."""
        if team is None:
            return self.link
        link = _less(self.link, self._barred(team))
        for number, (kind, cells) in self.stands.items():
            if kind == BRIDGE and number in self.owner and self.owner[number] not in team:
                for place in cells:
                    for d, off in enumerate(OFF):
                        link[place - off] &= ~(1 << d)
        return link

    def _up(self, place):
        """A tile on top of a wall, a tower or a keep. The way through a gate counts as ground."""
        what = self.logic[place]
        return what & (KEEP | WALL) and not what & STOCK and self.kind[place] not in GATES

    def _tops(self):
        return {
            place
            for place, what in enumerate(self.logic)
            if what & (KEEP | WALL) and self._up(place)
        }

    def _evenly(self, a, goals, shut, link, back, most=CELLS, lost=None):
        """{goal: cells of the way} by the two searches in which a diagonal step counts no more than a straight one:
        around the walls for those who do not go up (source: 0x00498A40, 0x004A9B20 - to a goal to which none leads the
        game lets them walk over the wall after all), and out of a moat (source: 0x00498020). A goal they do not meet is
        left out. `link`: the steps to spread along, `back`: those to come back along, `most`: how far to spread,
        `lost`: as in _spread."""
        spread = [0] * CELLS
        for place in shut:
            spread[place] = -1
        spread[a] = 1
        line, found, left = [a], {}, set(goals)
        for place in line:
            if place in left:
                found[place] = self._back(spread, a, place, back, lost)
                left.discard(place)
                if not left:
                    break
            if spread[place] > most:
                break
            for off in CLOCKWISE[link[place]]:
                if not spread[place + off]:
                    spread[place + off] = spread[place] + 1
                    line.append(place + off)
        return found

    def _wet(self, back=False):
        """The map of ways with the steps a soldier has who wades: along a moat, out of it onto open ground or stairs,
        and into it from the bank, wherever it is no cliff. `back`: those by which the game follows his way back from
        its end; there it asks a little less. source: 0x00498020, 0x004A97D0"""
        rev = self._rev
        cached = self._wet_cache.get(back)
        if cached is not None and cached[0] == rev:
            return cached[1][:]
        link, logic, height = self.link[:], self.logic, self.height
        if sys.byteorder == "little" and MOAT == 0x40000000:
            moat_bytes = bytes(memoryview(logic).cast("B")[3::4]).translate(_MOAT_TRANS)
            places, find = [], moat_bytes.find
            pos = find(1)
            while pos != -1:
                places.append(pos)
                pos = find(1, pos + 1)
        else:
            places = [place for place, what in enumerate(logic) if what & MOAT]
        for place in places:
            for d, off in enumerate(OFF):
                other = place + off
                lies, level = logic[other], abs(height[other] - height[place]) <= CLIFF
                if back:
                    out, into = level and not lies & CLOSED & ~MOAT, not lies & MOAT
                else:
                    out = level and (lies & (MOAT | STAIRS) or not lies & (CLOSED | KEEP | WALL))
                    into = level and not lies & (MOAT | WALL)
                link[place] |= bool(out) << d
                link[other] |= bool(into) << (d + 4) % 8
        self._wet_cache[back] = (rev, link[:])
        return link

    def _ashore(self, a, goals):
        """Those of the goals to which the game lets a soldier set out who wades: any in a moat, and on land what one
        gets to on foot from where he stands or from the banks of the water he stands in or beside - over no other
        water, though he could wade through that as well. source: setDestinationForUnit 0x0053D3D0, 0x004A6DF0"""
        near, water = {a}, [a]
        for place in water:
            for other in (place + off for off in OFF):
                wet = self.logic[other] & MOAT
                if other not in near and (wet or not self.logic[other] & CLOSED):
                    near.add(other)
                    water += [other] * bool(wet)

        def lands(goal):
            seen, todo = {goal}, [goal]
            for place in todo:
                if place in near:
                    return True
                fresh = [
                    place + off for off in CLOCKWISE[self.link[place]] if place + off not in seen
                ]
                seen.update(fresh)
                todo += fresh
            return False

        return {goal for goal in goals if self.logic[goal] & MOAT or lands(goal)}

    def _barred(self, team):
        """{cell: steps} through the gates of all places but those of `team`. A gate whose owner no list has told yet
        counts as open, as it does without `team`."""
        barred, foreign = {}, {number for number, owner in self.owner.items() if owner not in team}
        for place, steps in self.passage.items():
            for d, off in enumerate(OFF):
                for end in (place, place + off):
                    if steps >> d & 1 and self.kind[end] in GATES and self.number[end] in foreign:
                        barred[place] = barred.get(place, 0) | 1 << d
        return barred

    def gates(self, team):
        """The cells of the gates and drawbridges of everybody but these places. Whoever comes at them does well to take them
        for closed, whatever the map says now: a gate and its bridge shut as soon as an enemy of its owner is within 25
        tiles, for 1,200 ticks. source: the game's code, 0x004224F0 and 0x0041C570"""
        return {
            place
            for number, owner in self.owner.items()
            if owner not in team
            for kind, cells in (self.stands.get(number, (0, ())),)
            if kind in GATES or kind == BRIDGE
            for place in cells
        }

    def _locked(self, a, found, shut, barred, link):
        """The goals of {goal: cells of the way} to which the game does not let a unit set out: the way leads through
        a foreign gate, and with that gate closed there is none - else it may well walk through the open gate. `link`:
        the steps it has. source: updateSeparateAreaTileMap 0x004995E0 (all gates closed),
        findConnectingAreaBetweenTwoAreas 0x004A58A0"""
        through = [
            goal
            for goal, cells in found.items()
            if cells
            and any(barred.get(one, 0) >> OFF.index(two - one) & 1 for one, two in _steps(cells))
        ]
        if not through:
            return through
        reached = self._spread(a, (), shut, _less(link, barred), far=CELLS)[0]
        return [goal for goal in through if not reached[cell(goal)]]

    # ---- the time

    def _timed(self, kind, cells, group=(), state=MARCH, link=None):
        """The way over these cells. `link`: the steps assassins find who climb: every other one of their way is a
        climb, and where none is possible there is no way."""
        climbs = {}
        for i, (one, two) in enumerate(_steps(cells) if link else ()):
            if not link[one] >> OFF.index(two - one) & 1:
                climbs[i] = self.hangs(one, two)
        if None in climbs.values():
            return None
        delay, run, step = DELAY.get(kind, OTHERS), RUN.get(kind, 0), None
        recruit = kind in SOLDIERS and state == GATHER
        if recruit:
            run = RECRUITS_RUN.get(kind, 0)
        elif (
            kind in SOLDIERS
            and state not in (MARCH, SHIFT)
            and (state, kind) not in ((DIG, 71), (FILL, 71))
        ):
            run = 0
        elif (kind, state) in LOADED:
            run = 0
        if {*group} - {kind} and not recruit:
            # source: computeTribePercentages 0x005270F0 - the pace of a mixed group is that of its slowest
            step = max(DELAY.get(other, OTHERS) for other in (kind, *group))
        gait = delay, run, kind in TIRES, step, recruit, climbs
        enters = [PARTS * i + ENTERS[two - one] for i, (one, two) in enumerate(_steps(cells))] + [
            PARTS * len(cells)
        ]
        when, tick, part = [0], 0, 0
        for wait, parts in self._moves(cells, *gait):
            tick += wait
            part += parts
            if part >= enters[len(when) - 1]:
                when.append(tick)
        return Way(kind, [tile_of(place) for place in cells], when, tick, gait)

    def _moves(self, cells, delay, run, tires, step, recruit, climbs):
        """A walk move by move as the game counts it: (the ticks until the move, the parts of a step it makes). A move
        comes after `slow` ticks and makes one part, more when the unit runs; at every eighth move (every fourth where
        something is built) it looks at the ground anew - uphill and in water it slows down, and on level ground it
        keeps step with a mixed group (`step`) and does not run. A recruit never looks. Which move is the first to look
        nobody sees (the game counts on from walk to walk): here it is the eighth. A step that is a climb (`climbs`) is
        done with it. source: updateUnits 0x00579300, processUnitMove 0x00578C40, calculateUnitMovementSpeed 0x0052F7E0
        and its constants (OpenSHC UnitsStateConstants.hpp), state US_RALLYING in Update<unit>; for the climb
        commitMimmicLocation - over 71 climbs in recorded matches 0 to 6 ticks were left over (k1_schrittdauer.py)"""
        height, logic, kind = self.height, self.logic, self.kind
        part, moves, end = 0, 0, PARTS * (len(cells) - 1)
        high, deep, tired = height[cells[0]], 0, 0
        slow, held = delay if step is None else step, step is not None
        while part < end:
            if climbs and not part % PARTS and part // PARTS in climbs:
                i = part // PARTS
                (hangs, slides), enters = climbs[i], ENTERS[cells[i + 1] - cells[i]]
                yield slow + 1 + hangs, enters
                yield slides, PARTS - enters
                part += PARTS
                continue
            fast = 0 if tired or held else run
            tired -= tired > 0
            parts = min(fast + 1, end - part)
            part += parts
            yield slow + fast + 1, parts
            moves += 1
            if recruit or moves % 4:
                continue
            place = cells[_reached(cells, part)]
            what = logic[place]
            if moves % 8 and not (kind[place] or what & WALL):
                continue
            up = height[place] - high
            held = up == 0 and step is not None and not what & LADDER
            if held:
                slow = step
            elif what & LADDER:
                slow = delay
            elif abs(up) > CLIFF:
                high, slow = height[place], delay
            elif up >= 12:
                high, slow, tired = high + 4, delay + 5, 12 if tires else 0
            elif up >= 8:
                high, slow, tired = high + 4, delay + 4, 8 if tires else 0
            elif up >= 4:
                high, slow = high + 3, delay + 3
            elif up >= 2:
                high, slow = high + 2, delay + 1
            elif up >= 0:
                high, slow = high + up, delay
            elif up <= -4:
                high, slow = high - (4 if up <= -12 else 3 if up <= -8 else 2), delay
            else:
                high -= 1
            if what & (MARSH | MOAT):
                deep += 4 if deep < 24 else 0
                slow += 3 if deep < 5 else 4 if deep < 10 else 6
            elif what & FORD:
                deep += 4 if deep < 16 else 0
                slow += 2
            elif deep:
                deep = max(deep - 8, 0)
                slow += 3

    def march(self, ways):
        """{number of a unit: its way} of many who set out at the same tick -> the same ways with the times at which
        they really get on. They all may stand on one tile, but of those who walk on it only one goes on as it can, the
        others fall back a little at each move until the host is strung out - about one tile from man to man. None (no
        way) stays None. source: setMoveDelayForUnitsOnSameTiles 0x0052F260, called at every part of every step"""
        found = dict.fromkeys(ways)
        on, cells, late, part, due, turn, when, moves, line = {}, {}, {}, {}, {}, {}, {}, {}, []
        for number in sorted(number for number, way in ways.items() if way):
            way = ways[number]
            late[number], part[number], when[number] = 0, 0, [0]
            cells[number] = [cell(tile) for tile in way.tiles]
            moves[number] = self._moves(cells[number], *way.gait)
            insort(on.setdefault(cells[number][0], []), number)
            turn[number] = next(moves[number], None)
            due[number] = turn[number][0] if turn[number] else 0
            heappush(line, (due[number], number))
        while line:
            tick, number = heappop(line)
            if due[number] != tick:
                continue  # it was held up since
            way, places = ways[number], cells[number]
            late[number] = late[number] - 2 if late[number] > 1 else 0
            for _ in range(turn[number][1] if turn[number] else 0):
                on[places[_reached(places, part[number])]].remove(number)
                part[number] += 1
                here = _reached(places, part[number])
                if here == len(when[number]):
                    when[number].append(tick)
                there = on.setdefault(places[here], [])
                insort(there, number)
                for other, ticks in self._held_up(there, ways, due, late):
                    late[other] = ticks
                    if other != number:
                        due[other] += ticks
                        heappush(line, (due[other], other))
            turn[number] = next(moves[number], None)
            if turn[number]:
                due[number] = tick + turn[number][0] + late[number]
                heappush(line, (due[number], number))
            else:
                due[number] = None
                found[number] = Way(way.kind, way.tiles, when[number], tick, way.gait)
        return found

    @staticmethod
    def _held_up(there, ways, due, late):
        """Of those on one tile, by number: (who loses time now, how many ticks). Whoever walks as fast as the fastest
        goes on, the first of them only."""
        if len(there) < 2:
            return
        fastest = min(ways[number].gait[0] for number in there if due[number] is not None)
        for order, number in enumerate(there):
            if due[number] is None or late[number]:
                continue
            if ways[number].gait[0] > fastest:
                yield number, order // 2 + 1
            else:
                fastest = 0

    # ---- how narrow

    def across(self, zero, one, two, most=CELLS, link=None):
        """The tiles over which one gets on where a way leads from tile `zero` over tile `one` to tile `two`: whoever
        holds them all holds the place. They lie on a line of tiles that touch with their sides, straight or slanting,
        from what stands to the left of `one` to what stands to its right, with `zero` on its one side and `two` on the
        other; beyond `most` tiles to a side it counts no further. Of several lines it is the one that takes the fewest.
        A gate is five tiles wide or seven, but one gets in and out over a single one. An empty list: the way makes a
        corner there that one can cut, stepping from `zero` to `two` at once. `link`: the steps there are, if others
        than the map of ways has."""
        link, here = link or self.link, cell(one)
        if cell(two) - cell(zero) in CLOCKWISE[link[cell(zero)]]:
            return []
        back, step = (STEPS.index((x - one[0], y - one[1])) for x, y in (zero, two))
        right, sides = (back - step) % 8, []
        for side, between in ((-1, 8 - right), (1, right)):
            turns = sorted(
                range(1, between), key=lambda turn: abs(2 * turn - between)
            )  # straight across first
            # a diagonal has two staircases; one that begins with a tile of the way does not part it, but within a right
            # angle there is no other
            lines = [
                (turn, lean)
                for turn in turns
                for lean in (1, -1)
                if 0 < turn + lean < max(3, between)
            ]
            found = (_out(link, here, step, side * turn, side * lean, most) for turn, lean in lines)
            sides.append(min(found, key=len, default=[]))
        return [tile_of(place) for place in (*reversed(sides[0]), here, *sides[1])]

    def narrowest(self, way, most=CELLS, detour=None, closed=(), **how):
        """Where the way is narrowest: (its tile there, the tiles over which one gets on there), the first of several
        such places; None when there is none of at most `most` tiles. The tiles where it starts and ends do not count,
        nobody has to pass them. In open country the narrowest is a gap between two trees, and one walks around them:
        with `detour` only a place counts around which there is no way at most so many tiles longer - there it can be
        barred. `closed` and `how`: what way() was told besides."""
        tiles, best, fewest, others = way.tiles, None, most + 1, []
        link = (
            self.link if all(self.link[cell(tile)] for tile in tiles) else self._wet()
        )  # wading through a moat
        link = self.steep() if way.climbs else link  # up a wall he gets anywhere
        for i, three in enumerate(zip(tiles, tiles[1:], tiles[2:], strict=False), 1):
            found = self.across(*three, fewest, link)
            if not found or len(found) >= fewest or tiles[-1] in found:
                continue  # nobody is held up where he wants to go to
            if detour is None or not self._around(way, i, found, detour, others, closed, how):
                best, fewest = (tiles[i], found), len(found)
                if fewest == 1:
                    break
        return best

    def _around(self, way, i, tiles, detour, others, closed, how):
        """Whether a way at most `detour` tiles longer leads around the `tiles` side by side at its i-th tile. Two looks
        spare most searches over the whole map: whether one of the `others` does, the ways around found before (a new
        one is added), and whether there is one close by on the ground, where neither wall nor gate asks who walks."""
        closed, last = [*tiles, *closed], len(way.tiles) - 1
        if any(other.isdisjoint(tiles) for other in others):
            return True
        a, z = max(0, i - NEAR), min(last, i + NEAR)
        start, goal, far = cell(way.tiles[a]), cell(way.tiles[z]), z - a + detour
        near = self._evenly(start, {goal}, {*map(cell, closed)}, self.link, self.link, far + 1).get(
            goal
        )
        if (
            near
            and len(near) - 1 <= far
            and not any(self.logic[place] & (KEEP | WALL) for place in near)
        ):
            others.append({*way.tiles[:a], *map(tile_of, near), *way.tiles[z:]})
            return True
        other = self.way(way.kind, way.tiles[0], way.tiles[last], closed=closed, **how)
        if other is None or len(other.tiles) - 1 > last + detour:
            return False
        others.append({*other.tiles})
        return True

    # ---- where a unit that was seen is going, and where it came from

    def fits(self, kind, trail, starts, goals, group=(), team=None, beside=BESIDE, state=MARCH):
        """Which walks a unit that was seen may be on. `trail`: [(tick, tile)] of the views, the oldest first, as
        ai/brain/watch.py keeps it. `starts` and `goals`: tiles; None stands for the first and the last tile of the
        trail. Every walk from a start to a goal that passes all tiles seen, at most `beside` tiles off and in their
        order: {"from", "to", "off", "way", "at", "pace", "since"}, the best fit first and of equal ones the shortest.
        "at": how many ticks along the way it stood when it was last seen. "pace": how many times the reckoned time it
        took from the first view to the last (None when it has not moved). The trail may still hold the end of the walk
        before: so while no goal fits, the oldest view is dropped, and "since" is the tick of the first view that
        counted. With `starts` the whole trail has to fit. One search does for all goals, but every start needs one of
        its own: ask for the few that matter."""
        starts, goals = (places and [*places] for places in (starts, goals))
        moved = [i for i in range(len(trail) - 1) if trail[i][1] != trail[i + 1][1]] or [0]
        for since in (
            moved if starts is None else moved[:1]
        ):  # while it stands its walk has not begun
            views = trail[since:]
            first, last = views[0][1], views[-1][1]
            sources = [self.footing(first, last, kind)] if starts is None else starts
            aims = [self.footing(last, first, kind)] if goals is None else goals
            found = [
                walk
                for start in sources
                for walk in self._fitting(
                    kind, views, start, aims, goals is None, group, team, beside, state
                )
            ]
            if found:
                return sorted(found, key=lambda walk: (walk["off"], walk["way"].ticks))
        return []

    def _fitting(self, kind, trail, start, goals, onward, group, team, beside, state):
        """The walks of fits from one start. `onward`: it goes on from the last tile seen, nobody knows where to."""
        near = range(-beside, beside + 1)
        seen = [{cell((x + dx, y + dy)) for dx in near for dy in near} for _, (x, y) in trail]
        walks = [*self._courses(kind, start, goals, team, state=state).items()]
        if onward and walks[0][1]:
            goal, straight = walks[0]
            if self._straight(
                straight[0], straight[-1]
            ):  # to where it goes the game may not have taken that course
                others = self._spread(straight[0], {straight[-1]})[1].values()
                walks += [(goal, cells) for cells in others if cells != straight]
        for goal, cells in walks:
            if not cells or any(spot.isdisjoint(cells) for spot in seen):
                continue
            way = self._timed(kind, cells, group, state)
            fit = _fit(way, trail, beside)
            if fit:
                off, at, pace = fit
                walk = {"from": start, "to": goal, "off": off, "way": way, "at": at, "pace": pace}
                yield {**walk, "since": trail[0][0]}

    def ahead(self, walk, ticks):
        """The tile where a unit stands `ticks` ticks after it was last seen, if it is on this walk (one of fits). At
        the reckoned pace: that of a short trail ("pace") is too rough, with it the forecast came out worse."""
        return walk["way"].at(walk["at"] + ticks)

    def onward(self, kind, trail, ticks, group=(), team=None):
        """The tile where a unit stands `ticks` ticks after it was last seen when nothing is known of its goal: it goes
        on in the direction of the trail, around what stands in its way, as many tiles as at the pace of the trail."""
        (since, (x0, y0)), (last, (x, y)) = trail[0], trail[-1]
        if last == since:
            return x, y
        far = (
            ticks / (last - since) / 8
        )  # source: chosen here - eight aims in a line, the farthest first
        aims = [
            (round(x + (x - x0) * far * part), round(y + (y - y0) * far * part))
            for part in range(8, 0, -1)
        ]
        aims = [
            aim
            for aim in aims
            if on_map(aim) and (self.link[cell(aim)] or self.logic[cell(aim)] & MOAT)
        ]
        for way in filter(None, self.ways(kind, (x, y), aims, group, team).values()):
            return way.tiles[
                apart(way.tiles[0], way.tiles[-1])
            ]  # the farthest of them that it can reach
        return x, y

    # ---- workers

    def errands(self, kind, workplace, table, trees=()):
        """The places a worker of type `kind` walks between: {"work": the tile in front of his workplace, "fetch" and
        "bring": the tiles in front of the buildings he may fetch from and bring to, in the order of the game's list -
        it takes the first that has the good, or room for it}. `workplace`: the number of the building he works at.
        `trees`: those that can be felled, as hands.trees lists them: a woodcutter walks to the nearest one. Deer and
        cows are in no list: then "fetch" is empty. None when he has no workplace or is no worker."""
        at = {name: i for i, name in enumerate(table["columns"])}
        work = next((line for line in table["rows"] if line[at["number"]] == workplace), None)
        if work is None or kind not in WORK:
            return None

        def doors(wanted):
            mine = [line for line in table["rows"] if line[at["owner"]] == work[at["owner"]]]
            mine = [line for line in mine if line[at["type"]] == wanted]
            mine = [(line[at["entry_x"]], line[at["entry_y"]]) for line in mine]
            return [door for door in mine if door != (0, 0)]

        fetch, bring = WORK[kind]
        door = work[at["entry_x"]], work[at["entry_y"]]
        errands = {"work": door, "fetch": doors(fetch), "bring": doors(bring)}
        if kind == WOODCUTTER:
            errands["fetch"] = self._tree(door, trees)
        return errands

    def _tree(self, door, trees):
        """The tile from which a woodcutter at `door` fells the nearest tree. source: findTree 0x004F3B90 (the first of
        those equally near), findBestAdjacentClimbTileToTarget 0x004A5DA0"""
        reached = None
        for x, y in sorted(trees, key=lambda tree: apart(tree, door)):
            level = self.height[cell((x, y))]
            sides = [(x + dx, y + dy) for dx, dy in STEPS if self.link[cell((x + dx, y + dy))]]
            sides = [side for side in sides if abs(self.height[cell(side)] - level) <= CLIFF]
            if (
                sides and reached is None
            ):  # one search: when it meets none of these sides, it has gone everywhere
                reached = self._spread(cell(door), set(map(cell, sides)))[0]
            sides = [side for side in sides if reached[cell(side)]]
            if sides:
                return [min(sides, key=lambda side: apart(side, door))]
        return []


def _site(corner, side):
    """{(dx, dy): cell} of a square of tiles, as far as it lies on the map; `corner` is the one in the north-west."""
    x, y = corner
    spots = [(dx, dy) for dy in range(side) for dx in range(side)]
    return {(dx, dy): cell((x + dx, y + dy)) for dx, dy in spots if on_map((x + dx, y + dy))}


def _reached(cells, part):
    """The number of the tile on which a unit stands after so many parts of the steps along these cells."""
    steps, more = divmod(part, PARTS)
    return steps + (more > 0 and more >= ENTERS[cells[steps + 1] - cells[steps]])


def _steps(places):
    return zip(places, places[1:], strict=False)


def _less(link, barred):
    """A copy of the steps of `link` without the `barred` {cell: steps}."""
    link = link[:]
    for place, steps in barred.items():
        link[place] &= ~steps
    return link


def _out(link, start, step, turn, first, most):
    """Follow a line of cells out from a cell of a way that goes on in direction `step`, turned from it by so many
    eighths, until a step is not allowed; a diagonal goes as a staircase, `first` to the one side and then to the other.
    Returns those of its cells from which a step leads ahead, off the line - no more than `most`."""
    d, far = step + turn, most
    while True:
        line, lean = [start], first * (d % 2)
        while link[line[-1]] >> (d + lean) % 8 & 1 and len(line) <= far:
            line.append(line[-1] + OFF[(d + lean) % 8])
            lean = -lean
        found, on, lean = [], {*line}, first * (d % 2)
        for place in line[1:]:
            lean = -lean
            out, back = d + lean, d - lean + 4
            ahead = range(out + 1, back) if turn < 0 else range(back + 1, out + 8)
            if any(link[place] >> e % 8 & 1 and place + OFF[e % 8] not in on for e in ahead):
                found.append(place)
        if len(line) <= far or len(found) >= most:
            return found[:most]
        far *= 2  # along the front of a house no tile counts, but behind its corner they do


def _fit(way, trail, beside):
    """How well a trail fits a way: (the most tiles it lay off, the tick of the way at its last place, how many times
    the reckoned time it took), or None when it does not fit."""
    worst, marks = 0, []
    for _, tile in trail:
        off, index = way.beside(tile)
        if off > beside or (marks and index < marks[-1] - beside):
            return None
        worst = max(worst, off)
        marks.append(index)
    first, last = way.when[marks[0]], way.when[marks[-1]]
    pace = (trail[-1][0] - trail[0][0]) / (last - first) if last > first else None
    return worst, last, pace
