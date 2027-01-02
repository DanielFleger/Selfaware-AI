"""SamurAI's ring: a low wall around all that is hers, a moat right behind it and one gate with a drawbridge.

Daniel 25.12.2026, how he builds: a low wall staked out generously around his ground; behind it, towards the keep, a moat
three to four tiles wide; and a gatehouse that leads in over a drawbridge, so that nobody gets in while it is up unless he
fills the moat. Against assassins a small wall before a high one. It should follow the ground rather than be a block, and
take the deposits in where that can be done. 26.12.2026: she has to reckon it by herself on any map, also where the ground
slopes and no moat can be dug: the gates are to be as safe as can be all the same, with one tile at most by which
assassins come in.

  where it runs      plan(map, door, rects, me, team, foes, trees): a Ring, or None where there can be none - an
                     opponent stands at her very door. real_trees(rows): the trees it has to know of;
                     deposits(map, door, me): fields of stone and iron she may wish inside
  what comes next    Ring.parts(map): what does not stand yet or no longer whole, each part one order to the game with
                     its price, the one that is worth most first
  the moat           Ring.dig(map, men): the strokes of the brush that mark what is to be dug next;
                     Ring.orders(map, idle, busy): where to send those to dig who have nothing to do
  is it closed       Ring.leaks(map): where one still gets in on foot, Ring.climbs(map): where an assassin does over the
                     walls, [] for nowhere - asked of the plan (Ring.done) or of what really stands;
                     Ring.gate.deck(): where nobody may stand, or the bridge does not go up
  what fits inside   Ring.clear(corner, side): whether a house there would be inside and in nobody's way;
                     Ring.strays(...): her workplaces whose people have to go out by the gate

It decides nothing: when to build, with whose stone and whether at all is not its business.

HOW. Of all lines of walls that part her land from the rest it takes the one with the fewest new tiles (line). So it
follows the land by itself: water, rock, the edge of the map and what stands of her own walls cost nothing. Whether a
tile holds an enemy up comes from the map of ways (ways.py), so a line may run slanted. The gate stands where the way
of the enemies is longest: there the last gap of the wall stays open until the end. Everything is dug and built from
that same map, read anew: what the game refused, what was shot down and what burnt comes up again by itself.

A line that runs along an old wall of hers stays open where stairs lead up to that wall from outside: Ring.leaks names
the place, and the stairs have to be torn down, for the game builds no wall over them. Whose a wall is no map tells:
one far from every house of an opponent counts as hers.

An assassin climbs every wall. Moat and second wall stop him behind it, but not everywhere: not where there is no room
for either; not where the land falls so steeply inwards that the tops of both walls lie level - the line keeps away from
there if that takes only a few tiles more -; not at a gate without a bridge - where the ground is too high or too narrow
for one -, for it stands right in the line, and from the wall beside it he gets onto its roof and may take it; and at
the edge of a cliff he climbs onto the second wall from its foot. There, and only there, the wall is a crenel with a
merlon on it (_merlons): nobody climbs such a tile, and onto every other one he may still step from a top beside it - its
merlon comes a tick after it, and the game reckons the steps no more then (loose) -, so that is to bear one, too. What
is left Ring.climbs names: over an old wall that leads from outside to within; over a single tile where the game takes
no crenel; and, after a siege, over a crenel that was shot down in the middle of a row - laid anew between two that
stand it gets no merlon. The open gate shuts before one who is hidden as before anybody (source: 0x004224F0 with
0x00532BA0, read). With a bridge he stands at the water then; without one he who is on his way through climbs the shut
gate, at one tile, the one before its middle, and hangs there for 370 ticks: that is where her shooters have to aim.
source: 0x00497280; seen once, 27.12.2026, in a match of SamurAI's (r27_aufnahmen.py)

NOT in here: that the game takes a drag of walls only while no enemy is within 15 tiles of it and nobody stands on it;
what an enemy who has taken her gate can do; and what it means to a mate - with its one gate a ring across a pass shuts
him off, too (Ways.way on opened(Ring.built, Ring.gate) tells it). The rules of the game it rests on, seen or read:
DD-Berichte/SAI/belege/2026-12-26_burgring/notizen_bauregeln_des_spiels.md.
"""

import heapq
import importlib.util
import os
import sys
import threading
from collections import deque, namedtuple

_BG_GATE = threading.Event()
_BG_GATE.set()
_BG_LOCAL = threading.local()


class _PlanCancelled(BaseException):
    """Raised cooperatively inside an in-process background `ring` thread when cancelled."""


def _bg_yield():
    """Cooperate with `Player.step()` when running inside an in-process background `ring` thread:
    pause while `MainThread` is inside `Player.step()` (eliminating Python GIL starvation on
    short Rust FFI calls) and abort promptly when `Mason.cancel()` invalidates this generation."""
    check = getattr(_BG_LOCAL, "cancel_check", None)
    if check is not None:
        if not _BG_GATE.is_set():
            _BG_GATE.wait()
        if check():
            raise _PlanCancelled()


def _load(name):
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
        sys.modules.pop(key, None)
        raise
    return module


ways = _load("ways")
_native = ways._native
_MERLON_TRANS = bytes(1 if b & 0x40 else 0 for b in range(256))
OFF, AROUND, WIDE, CELLS, SIZE = ways.OFF, ways.AROUND, ways.WIDE, ways.CELLS, ways.SIZE
cell, tile_of, apart = ways.cell, ways.tile_of, ways.apart
STRAIGHT = OFF[::2]
PAST = {
    OFF[d]: (OFF[d - 1], OFF[(d + 1) % 8]) for d in (1, 3, 5, 7)
}  # a slanted step: the two tiles it leads between

# How far from her keep the game lets her build walls: half a side of the map -> tiles, 70 on the largest maps.
# source: ClickPlaceWall 0x004819D0 with 0x004A1C40 and 0x004FBC30
REACH, FAR = {80: 45, 100: 50, 150: 60}, 70
# And from which tile it measures that, counted from the north-west corner of the keep: the side of it on which its door
# lies (0 north, 2 east, 4 south, 6 west) -> the tile. Is the door in the east or west, it takes the other side.
# source: 0x00456FD0; so it is with the 542 keeps of 135 maps and saved games (r12). Seen in a match, too: with the tile
# in the south of a keep whose door is in the north four of 40 drags were refused, all of them more than 70 tiles away
ENTRY = {0: (3, -1), 2: (-1, 3), 4: (3, 7), 6: (7, 3)}
OPPONENT = (
    7  # source: 0x004A9200 - so near to what an opponent owns she builds nothing, in straight steps
)
LOW = 12  # source: setTerrain 0x00512940, 0x004F9A60 - no higher is the ground a moat is dug in or a bridge stands on
UNEVEN = 12  # source: 0x004F9A60 - so far may the tiles below a house differ in height
# What lies on a tile, besides what ways.py names. source: the game's LogicLayer (OpenSHC Logic1.hpp)
FARM, STONE, IRON, FIELD, REAL_TREE = (
    0x4,
    0x20000,
    0x80000,
    0xF000000,
    0x2000,
)  # FARM: land cleared for one
LOW_WALL, PLANNED = 0x10000, 0x4000  # PLANNED: marked for a moat and not dug yet
CRENELLED = 0x200  # a crenel; whether a merlon stands on it ways.MERLON tells
NO_HOUSE = (
    0x70000401
    | FARM
    | FIELD
    | ways.BORDER
    | ways.RIVER
    | ways.FORD
    | ways.ROCK
    | ways.STOCK
    | ways.WALL
)
# source: validateWallBuildPath 0x005029D0, setTerrain 0x00512940, 0x004F9A60 - where the game takes no wall, no moat
# and no house. 0x70000401: sea, a building, a keep, marsh, a moat. Over stairs it takes a wall and lays none
# (placeWalls 0x00502F30)
NO_WALL = NO_HOUSE & ~(FIELD | ways.WALL) | ways.STAIRS
NO_MOAT = NO_HOUSE | ways.TREE | STONE | IRON
NO_WAY = ways.WALL | ways.KEEP  # where nobody comes to a gate, though people may stand on it
SHRUBS = frozenset(
    [*range(5, 15), *range(16, 20)]
)  # source: 0x005029D0 - the kinds of trees a wall is built over

# What she orders. source: the game's build commands (mapper), read; walls and prices measured in team probe 20
WALL, HIGH_WALL, CRENEL, BRIDGE, MOAT = (
    46,
    25,
    26,
    105,
    21,
)  # MOAT is the number of a command of its own
GATE = {
    0: (144, 0x51),
    2: (145, 0x50),
}  # one goes through it north and south, or east and west: mapper, direction
GATEHOUSE, SIDE = (
    46,
    5,
)  # its type in the list of buildings; it and the bridge have five tiles a side
TALL = {
    WALL: 60,
    HIGH_WALL: 90,
    CRENEL: 68,
}  # source: placeWalls 0x00502F30; 68 and 98 on ground of 8 in team probe 20
PRICE = {WALL: 0.25, HIGH_WALL: 0.5, CRENEL: 0.5}  # stone a tile. source: 0x0041C190
SHOWS = {
    WALL: LOW_WALL,
    HIGH_WALL: 0,
    CRENEL: LOW_WALL | CRENELLED | ways.MERLON,
}  # besides ways.WALL
GATE_STONE, BRIDGE_WOOD = (
    10,
    10,
)  # Vanilla fallback costs; live costs resolve from `rules.building_costs` via `building_costs_for_rules()`
_BT_GATEHOUSESMALL = 46  # OpenSHC BuildingType.hpp: BT_GATEHOUSESMALL
_BT_DRAWBRIDGE = 49  # OpenSHC BuildingType.hpp: BT_DRAWBRIDGE
# OpenSHC-verified units capable of filling moats (UIT_FILL_MOAT):
# Euro Archer (22), Spearman (24), Pikeman (25), Maceman (26), Engineer (30), Slave (71),
# and Assassin (73, verified in OpenSHC UpdateAssassin.cpp:743).
FILLS_MOATS = frozenset({22, 24, 25, 26, 30, 71, 73})
MAX_MERLON_ITERS = 64  # Hard cap on merlon/prop expansion iterations in `plan()`


def building_costs_for_rules(rules=None):
    """Return `(gate_stone, bridge_wood)` from live `rules.building_costs`, falling back to Vanilla."""
    if rules is None:
        return GATE_STONE, BRIDGE_WOOD
    if isinstance(rules, dict) and "gate_stone" in rules and "bridge_wood" in rules:
        return int(rules["gate_stone"]), int(rules["bridge_wood"])
    b_costs = getattr(rules, "building_costs", None)
    if b_costs is None and isinstance(rules, dict):
        b_costs = rules.get("building_costs")
    if not b_costs:
        return GATE_STONE, BRIDGE_WOOD
    gate_cost = b_costs.get(_BT_GATEHOUSESMALL)
    bridge_cost = b_costs.get(_BT_DRAWBRIDGE)
    # Schema building_costs tuple layout: (wood, stone, iron, pitch, gold)
    gate_stone = (
        gate_cost[1]
        if isinstance(gate_cost, (tuple, list)) and len(gate_cost) >= 2
        else (gate_cost.get("stone", GATE_STONE) if isinstance(gate_cost, dict) else GATE_STONE)
    )
    bridge_wood = (
        bridge_cost[0]
        if isinstance(bridge_cost, (tuple, list)) and len(bridge_cost) >= 1
        else (
            bridge_cost.get("wood", BRIDGE_WOOD) if isinstance(bridge_cost, dict) else BRIDGE_WOOD
        )
    )
    return gate_stone, bridge_wood


def picklable_rules_costs(rules=None):
    """Extract a plain picklable `dict[str, int]` of ring building costs for subprocess workers."""
    if rules is None:
        return None
    gate_stone, bridge_wood = building_costs_for_rules(rules)
    return {"gate_stone": int(gate_stone), "bridge_wood": int(bridge_wood)}


WIDTH = 3  # source: Daniel 25.12.2026 - a moat three to four tiles wide
ROOM = 10  # source: chosen here, for his "generously": so many tiles lie between her houses and the wall. It costs
# next to nothing: 6, 8, 10 or 12 tiles make 225, 232, 234 or 236 of wall at her place 2 on Green Haven
DRAG = 8  # source: chosen here - whoever stands on one tile of a drag spoils the whole of it
DRY = round(
    PRICE[HIGH_WALL] / PRICE[WALL]
)  # where no moat can be dug a tile costs that much more: the second wall
BARE = 5  # source: chosen here - and so much more where a second wall is no help either: right beside a ford or a marsh
# it has no room, and on a steep slope its top lies level with that of the first
WINDOW = (
    22  # source: chosen here - so far around a gate the line is laid anew, the rest of it stays
)
ASIDE = (
    0,
    8,
    16,
)  # source: chosen here - where no gate fits into the line, places so far from it are looked at
TRIES = 12  # source: chosen here - of so many places for the gate the one with the shortest line is taken; if no line
# leads to any of them, the next one to which one does
SPREAD = 40  # source: chosen here - and those are taken from this many, over all the places that would do
CROWD = 5  # source: 0x005111D0 - so many people dig at one tile: each adds 20 to its count, from 100 on nobody takes it
MANY = 1 << 30  # more than anything here can cost

# What a tile is to the line: nobody gets over it; nor slanted past it; a wall may stand there; a tree - as good as a
# wall while it stands, and room for one when it is felled; one gets over it and no wall may stand there
CLOSED, CORNER, FREE, WOODS, OPEN = range(5)
ACROSS = range(-2, 3)  # the tiles of a gate, counted from the middle one

Part = namedtuple("Part", "kind mapper turn start end tiles stone wood later")
Part.__doc__ = """One order to the game. `kind`: "wall" - a drag from `start` to `end`; a crenel (`mapper` CRENEL) is
always one tile, for the game takes none that has no wall straight beside it yet; "gate" and "bridge" - a house with its
north-west corner at `start`, `turn` is its direction; "moat" - the tiles beside the bridge, which Ring.dig marks first
of all; "second" - the same as "wall" for the high wall right behind the low one, where no moat can be dug. `later`: so
far the nearest enemy has to walk to her once this part stands, too - a few steps less where he cuts a corner through
another gap; None when he does not get in any more. He comes from the door of his keep, or where no way leads from there
to her from as far as the game lets her build."""


def real_trees(rows):
    """[(x, y)] of the trees that are no shrubs, whatever state they are in, from rows of the bridge's list of trees:
    hands.tree_rows(text, ("x", "y", "zustand", "art"))."""
    return [(x, y) for x, y, state, kind in rows if state and kind not in SHRUBS]


# ---- her keep


def doorway(m, me):
    """(The tile in front of the door of her keep, the tile from which the game measures how far she may build), from
    the parts of that door on the map; None if there are none. The list of buildings does not name them: there the
    entry of every keep is in the south."""
    for number, (kind, cells) in m.stands.items():
        if kind == ways.KEEP_DOOR and m.owner.get(number) == me:
            for side, (dx, dy) in ENTRY.items():
                keep = cells[0] - OFF[side]
                if m.kind[keep] in ways.KEEPS:
                    x, y = tile_of(m.stands[m.number[keep]][1][0])
                    return tile_of(cells[0]), (x + dx, y + dy)
    return None


def reach(m):
    """How far from the entry of her keep (doorway) the game lets her build."""
    middle = SIZE // 2
    half = next(
        (
            n
            for n in range(middle, 0, -1)
            if not m.logic[cell((middle, middle + n - 1))] & ways.BORDER
        ),
        0,
    )
    return next((far for size, far in sorted(REACH.items()) if half <= size), FAR)


# ---- sets of cells


def square(corner, side, more=0):
    """The cells of a square of tiles and of so many tiles around it, as far as they lie on the map."""
    x, y = corner
    rows = range(max(0, y - more), min(SIZE, y + side + more))
    return {
        cell((a, b)) for b in rows for a in range(x - more, x + side + more) if ways.on_map((a, b))
    }


def grown(cells, far):
    """The cells and all at most `far` straight steps from one of them."""
    seen, edge = set(cells), set(cells)
    for _ in range(far):
        edge = {c + off for c in edge for off in STRAIGHT} - seen
        seen |= edge
    return seen


def around(cells, far):
    """The cells and all at most `far` tiles from one of them, a slanted step counting one."""
    rows = {c + dx for c in cells for dx in range(-far, far + 1)}
    return {c + dy * WIDE for c in rows for dy in range(-far, far + 1)}


class _Walk:
    """Callable steps(cell) for people on foot, exposing link for inlined flood/path."""

    __slots__ = ("_link",)

    def __init__(self, link):
        self._link = link

    def __call__(self, c):
        return [c + off for off in ways.CLOCKWISE[self._link[c]]]


def flood(steps, starts, shut=(), most=CELLS):
    """{cell: how many steps away} of all one gets to in at most so many, the near ones first; `steps(cell)`: where one
    gets from it."""
    _bg_yield()
    if isinstance(steps, _Walk) and _native is not None and _native.enabled():
        res = _native.ring_flood(steps._link, starts, shut, most)
        if res is not None:
            return res
    far = {c: 0 for c in starts if c not in shut}
    todo = deque(far)
    pop = todo.popleft
    push = todo.append
    if isinstance(steps, _Walk):
        link, look = steps._link, ways.CLOCKWISE
        if not shut:
            while todo:
                c = pop()
                n = far[c] + 1
                if n > most:
                    break
                for off in look[link[c]]:
                    other = c + off
                    if other not in far:
                        far[other] = n
                        push(other)
        else:
            while todo:
                c = pop()
                n = far[c] + 1
                if n > most:
                    break
                for off in look[link[c]]:
                    other = c + off
                    if other not in far and other not in shut:
                        far[other] = n
                        push(other)
        return far
    while todo:
        c = pop()
        n = far[c] + 1
        if n > most:
            break
        for other in steps(c):
            if other not in far and other not in shut:
                far[other] = n
                push(other)
    return far


def path(steps, starts, goals, shut=()):
    """The cells of a shortest way from one of `starts` to one of `goals`, or None."""
    _bg_yield()
    if isinstance(steps, _Walk) and _native is not None and _native.enabled():
        handled, found = _native.ring_path(steps._link, starts, goals, shut)
        if handled:
            return found
    came = dict.fromkeys(starts)
    todo = deque(came)
    pop = todo.popleft
    push = todo.append
    if isinstance(steps, _Walk):
        link, look = steps._link, ways.CLOCKWISE
        while todo:
            c = pop()
            if c in goals:
                found = [c]
                while came[found[-1]] is not None:
                    found.append(came[found[-1]])
                return found
            for off in look[link[c]]:
                other = c + off
                if other not in came and other not in shut:
                    came[other] = c
                    push(other)
        return None
    while todo:
        c = pop()
        if c in goals:
            found = [c]
            while came[found[-1]] is not None:
                found.append(came[found[-1]])
            return found
        for other in steps(c):
            if other not in came and other not in shut:
                came[other] = c
                push(other)
    return None


def walk(m):
    """steps(cell) of people on foot."""
    return _Walk(m.link)


def odd(c):
    """Whether x + y is: there the game sets the merlon of a crenel together with it, elsewhere a moment later."""
    return (c % WIDE + c // WIDE) % 2


def loose(m):
    """steps(cell) of people on foot, those among them that may be left from before: nobody reckons the steps anew when
    the merlon comes later than its crenel, so one still gets onto that from a top about as high, and off it. source:
    placeWalls 0x00502F30, updateGfxLayer 0x00509180; so it is with 82 of the 421 of these in 22 saved games and with
    none of the 1,649 others (r21)"""
    if _native is not None and _native.enabled():
        out_link = _native.ring_loose(m.link, m.logic, m.height, m.kind, m.passage)
        if out_link is not None:
            return _Walk(out_link)
    if sys.byteorder == "little" and ways.MERLON == 0x400000:
        b = bytes(memoryview(m.logic).cast("B")[2::4]).translate(_MERLON_TRANS)
        late, find = [], b.find
        pos = find(1)
        while pos != -1:
            if not odd(pos):
                late.append(pos)
            pos = find(1, pos + 1)
    else:
        late = [c for c, lies in enumerate(m.logic) if lies & ways.MERLON and not odd(c)]
    if late:
        m = laid(m)
        for c in late:
            m.logic[c] &= ~ways.MERLON
        for c in {c + off for c in late for off in AROUND}:
            m._relink(c)
    return walk(m)


def climb(m):
    """steps(cell) of an assassin: as people walk, and up and down any wall straight beside him, however high it stands,
    but up none with a merlon on it. source: 0x00498400 with 0x00497280"""
    step = loose(m)

    def steps(c):
        lies, near = m.logic[c] & ways.WALL, () if m.number[c] else [c + off for off in STRAIGHT]
        near = [n for n in near if not (m.number[n] or m.logic[n] & ways.CLOSED)]
        return step(c) + [n for n in near if m.logic[n] & ways.WALL != lies]

    return steps


def distances(m, starts):
    """{cell: how far it is}, as the game counts when it looks for a way: a slanted step is two."""
    _bg_yield()
    link, look = m.link, ways.LOOK
    far, lines, n = {}, [list(starts), [], []], 0
    while any(lines):
        for c in lines[0]:
            if c not in far:
                far[c] = n
                for off, slant in look[link[c]]:
                    if c + off not in far:
                        lines[1 + slant].append(c + off)
        lines, n = [*lines[1:], []], n + 1
    return far


def through(m, cells, out, come):
    """{cell: how long the shortest way is that crosses it}, for the ways that lead from one side to the other over
    nothing but these cells. `out`, `come`: how far everything else is from where the ways begin and where they end."""

    def into(far):
        """How far the cells are from one side, along others of them if need be."""
        found, todo = {}, []
        for c in cells:
            for d, off in enumerate(OFF):
                n = c + off
                if n in far and n not in cells and m.link[n] >> (d + 4) % 8 & 1:
                    todo.append((far[n] + 1 + d % 2, c))
        heapq.heapify(todo)
        while todo:
            n, c = heapq.heappop(todo)
            if c not in found:
                found[c] = n
                for off, slant in ways.LOOK[m.link[c]]:
                    if c + off in cells and c + off not in found:
                        heapq.heappush(todo, (n + 1 + slant, c + off))
        return found

    there, back = into(out), into(come)
    return {c: there[c] + back[c] for c in there if c in back}


def digs(m, c):
    """Whether the game takes a moat on a tile, as far as the map tells."""
    return not (m.logic[c] & NO_MOAT or m.number[c] or m.height[c] > LOW)


# ---- the land


class Net:
    """The land around her keep as the line sees it: `what` each tile is to it and which `steps` lead over what a wall
    can shut. Houses and trees count as open here: they can fall. `m`: the map with every gate open, for the people of
    him whose it is get through; `centre`: the tile from which the game measures how far she may build; `gates`: the
    cells of her own gates. `outside`: where the ring must not reach - beyond the game's range, near what an opponent
    owns, and on from there where no wall may stand."""

    def __init__(self, m, centre, me, team, trees=()):
        self.m = m = opened(m)
        self.centre, self.far, self.trees, self.step = (
            centre,
            reach(m),
            set(map(cell, trees)),
            walk(m),
        )
        self.field = cells = square(centre, 1, self.far + 1)
        self.foreign = self._foreign(team)
        self.high = set()  # where one would step from the ground onto a low wall
        self.behind = set()  # tiles of high wall behind the line, each to hold a crenel in it
        self.what = bytearray(CELLS)
        for c in cells:
            self.what[c] = self._what(c)
        kinds = (*ways.GATES, ways.BRIDGE)
        hers = [
            cells
            for n, (kind, cells) in m.stands.items()
            if kind in kinds and m.owner.get(n) in (None, me)
        ]
        self.gates = {c for site in hers for c in site if self.what[c] < FREE}
        self.steps = {}
        for c in cells:
            self._note(c)
        out = {c for c in self.steps if c in self.foreign or apart(tile_of(c), centre) > self.far}
        self.outside = flood(
            lambda c: [n for n in self.steps[c] if self.what[n] == OPEN], out
        ).keys()
        dry = [c for c in self.steps if m.link[c] and not digs(m, c) and c not in self.outside]
        self.dear, self.bare = (
            around(dry, WIDTH),
            around([c for c in dry if self.what[c] == OPEN], 1),
        )
        self.bare |= {n + off for n in dry for off in OFF if self._over(n + off, n)}

    def _foreign(self, team):
        """Where the game lets her build no wall because of what opponents own."""
        m = self.m
        theirs = [
            n for n, owner in m.owner.items() if owner and owner not in team and n in m.stands
        ]
        near = grown({c for n in theirs for c in m.stands[n][1]}, OPPONENT - 1)
        walls = flood(
            lambda c: [c + off for off in OFF if self.wall(c + off)], filter(self.wall, near)
        )
        return near | grown(walls, OPPONENT - 1)

    def wall(self, c):
        lies = self.m.logic[c]
        return lies & ways.WALL and not (lies & (ways.STOCK | ways.STAIRS) or self.m.number[c])

    def _what(self, c):
        m, lies, kind = self.m, self.m.logic[c], self.m.kind[c]
        if lies & ways.BORDER:
            return CORNER
        if self.wall(c) or kind in ways.GATES or kind in ways.TOWERS or kind in ways.KEEPS:
            return OPEN if c in self.foreign else CORNER
        if kind == ways.BRIDGE and c not in self.foreign:
            return CLOSED
        if lies & ways.CLOSED & ~ways.TREE and not (m.link[c] or m.number[c]):
            return CLOSED
        if m.number[c] or lies & NO_WALL or c in self.foreign:
            return OPEN
        near = [
            c + off
            for off in OFF
            if m.link[c + off] and not m.logic[c + off] & (ways.WALL | ways.KEEP)
        ]
        tops = [m.height[n] - m.height[c] for n in near]
        if any(abs(top - TALL[WALL]) <= ways.CLIFF for top in tops):
            self.high.add(c)
            if any(abs(top - TALL[HIGH_WALL]) <= ways.CLIFF for top in tops):
                return OPEN
        return WOODS if lies & ways.TREE and (lies & REAL_TREE or c in self.trees) else FREE

    def _over(self, c, n):
        """Whether one would walk from the top of the wall on a cell onto that of the second one on its neighbour."""
        first = TALL[HIGH_WALL if c in self.high else WALL]
        return abs(self.m.height[c] + first - self.m.height[n] - TALL[HIGH_WALL]) <= ways.CLIFF

    def _step(self, c, d):
        """Whether one gets from a cell to its neighbour or back, or would if a house or a tree there fell."""
        m, n = self.m, c + OFF[d]
        if m.link[c] >> d & 1 or m.link[n] >> (d + 4) % 8 & 1:
            return True
        falls = m.number[c] or m.number[n] or (m.logic[c] | m.logic[n]) & ways.TREE
        return bool(falls) and abs(m.height[c] - m.height[n]) <= ways.CLIFF

    def _note(self, c):
        """Note where one gets from a cell."""
        self.steps.pop(c, None)
        what = self.what
        if what[c] >= FREE:
            out = [d for d in range(8) if what[c + OFF[d]] >= FREE and self._step(c, d)]
            self.steps[c] = [c + OFF[d] for d in out if d % 2 == 0 or not self._shut(c, d)]

    def _shut(self, c, d):
        """Whether a slanted step need not be shut by itself: where walls shut both straight ways around it, nobody
        squeezes through between them either."""
        for e in (d - 1, (d + 1) % 8):
            side = c + OFF[e]
            if self.what[side] == CORNER:
                continue
            if (
                self.what[side] != FREE
                or not self._step(c, e)
                or not self._step(side, (2 * d - e) % 8)
            ):
                return False
        return True

    def put(self, new):
        """Make something else of cells: {cell: what} -> {cell: what it was}."""
        was = {c: self.what[c] for c in new}
        for c, what in new.items():
            self.what[c] = what
        for c in {c + off for c in new for off in AROUND}:
            self._note(c)
        return was

    def walk(self, c):
        return self.steps.get(c, ())

    def through(self, c):
        """Where her people get from a cell: over the land and through her own gates."""
        if c in self.gates:
            return self.step(c)
        return [*self.walk(c), *(n for n in self.step(c) if n in self.gates)]

    def level(self, c):
        """The up to eight tiles around a cell that are about as high, but none past the corner of two walls."""
        height, what = self.m.height, self.what
        near = [
            d
            for d in range(8)
            if c + OFF[d] in self.steps and abs(height[c + OFF[d]] - height[c]) <= ways.CLIFF
        ]
        shut = [
            d for d in (1, 3, 5, 7) if what[c + OFF[d - 1]] == what[c + OFF[(d + 1) % 8]] == CORNER
        ]
        return [c + OFF[d] for d in near if d not in shut]


def line(net, inside, outside, only=None):
    """The cheapest line of walls between two sets of cells, of several the one nearest to `inside`; None if there is
    none. A tile costs one, DRY more where no moat can be dug near it, and BARE more where even a second wall beside it
    has no room or is no help. `only`: the cells to look at.

    A smallest cut (Ford and Fulkerson): as many ways from inside to outside as fit through the tiles side by side;
    where the search for one more is stuck, there is the line. Beside a cliff there can be one a tile shorter: it puts
    no wall onto the cliff only to shut the slanted step past its edge."""
    steps = (
        net.steps
        if only is None
        else {c: [n for n in net.steps[c] if n in only] for c in only if c in net.steps}
    )
    inside, outside = {c for c in inside if c in steps}, {c for c in outside if c in steps}

    def bare(c):
        """Where one gets from a cell without crossing one that may carry a wall."""
        return [n for n in steps[c] if n in outside or net.what[n] == OPEN]

    if not outside.isdisjoint(flood(bare, inside)):
        return None
    far = flood(steps.__getitem__, outside)
    ahead = {
        c: sorted((n for n in steps[c] if n not in inside), key=far.__getitem__)
        for c in far
        if c not in outside
    }
    price = {c: 1 + DRY * (c in net.dear) + BARE * (c in net.bare) for c in ahead}
    room = {c: MANY if net.what[c] == OPEN else price[c] for c in ahead}
    over = {}  # how many ways lead from one cell to the next
    starts = [c for c in inside if ahead.get(c)]
    while True:
        seen, found = set(), False
        for start in starts:
            while way := _one_more(ahead, room, over, start, outside, seen):
                found = True
                for (c, leaves), (n, comes) in zip(way, way[1:], strict=False):
                    if c == n:
                        room[c] += leaves - comes
                    elif leaves:
                        over[c, n] = over.get((c, n), 0) + 1
                    else:
                        over[n, c] -= 1
        if not found:
            return {c for c in ahead if (c, 0) in seen and (c, 1) not in seen}


def _one_more(ahead, room, over, start, outside, seen):
    """One more way for `line`, or None: [(cell, 0 where it comes in or 1 where it leaves)]. `seen`: where none is."""
    way, tries = [(start, 1)], [iter(ahead[start])]
    while way:
        c, leaves = way[-1]
        to = None
        if leaves:
            for n in tries[-1]:
                if n in outside:
                    return [*way, (n, 0)]
                if (n, 0) not in seen:
                    to = n, 0
                    break
            if to is None and (c, 0) not in seen:
                to = c, 0  # whoever comes to where it leaves takes back a way that leads through it
        elif room[c] and (c, 1) not in seen:
            to = c, 1
        else:
            to = next(((n, 1) for n in tries[-1] if over.get((n, c)) and (n, 1) not in seen), None)
        if to is None:
            way.pop()
            tries.pop()
        else:
            seen.add(to)
            way.append(to)
            tries.append(iter(ahead[to[0]]))
    return None


# ---- the gate


class Gate(namedtuple("Gate", "front out bridge")):
    """A small gatehouse, with a drawbridge before it or without one. `out`: the way one leaves by it, as ways.STEPS
    counts (0 north, 2 east, 4 south, 6 west); `front`: the middle tile of the outermost row, which lies in the line of
    the wall. Three plain values: whoever writes them down can hand the same gate to `plan` again."""

    __slots__ = ()

    @property
    def depth(self):
        """How many rows of tiles the two take."""
        return SIDE + SIDE * self.bridge

    def corner(self, row):
        """The corner tile, as an order names it, of the square of SIDE rows that begins with this one."""
        (x, y), (dx, dy) = self.front, ways.STEPS[self.out]
        x, y = x - row * dx, y - row * dy
        return x - 2 * abs(dy) - (SIDE - 1) * (dx > 0), y - 2 * abs(dx) - (SIDE - 1) * (dy > 0)

    def buildings(self):
        """[(type, what to call it, its corner tile)]"""
        house = [(GATEHOUSE, "gate", self.corner(self.depth - SIDE))]
        return house + [(ways.BRIDGE, "bridge", self.corner(0))] * self.bridge

    def at(self, row, column):
        """The cell so many rows in from the outermost one and so many tiles to the side of the middle."""
        return cell(self.front) - row * OFF[self.out] + column * (WIDE if self.out % 4 else 1)

    def block(self, rows, columns):
        first, out, aside = cell(self.front), OFF[self.out], WIDE if self.out % 4 else 1
        return {first - row * out + column * aside for row in rows for column in columns}

    def house(self):
        return self.block(range(self.depth - SIDE, self.depth), ACROSS)

    def takes(self):
        """What the two are to the line."""
        return {
            **dict.fromkeys(self.block(range(self.depth), ACROSS), CLOSED),
            **dict.fromkeys(self.house(), CORNER),
        }

    def water(self):
        """The cells of the bridge's own moat. source: measured under 24 bridges (r2)"""
        return self.block((1, 2, 3), ACROSS) if self.bridge else set()

    def beside(self):
        """The cells beside the bridge that have to be dug, or one gets onto it from the side."""
        return self.block(range(1, SIDE), (-3, 3)) if self.bridge else set()

    def deck(self):
        """The cells of the bridge on which nobody may stand, friend or foe: as long as one does it stays down, though
        the gate is shut. On the six tiles in the middle of its outer columns one may. source: 0x004FAEE0 with the table
        at 0x00B4B140; so it was in the match: one of her slaves held it down for good, two on those six did not"""
        return (
            self.block(range(SIDE), range(-1, 2)) | self.block((0, SIDE - 1), (-2, 2))
            if self.bridge
            else set()
        )


def fits(net, gate, keep):
    """Whether the two may stand there with a free tile all around them and a moat on both sides of the bridge."""
    near = gate.block(range(-1, gate.depth + 1), range(-3, 4))
    free = near.isdisjoint(keep) and all(net.what[c] == FREE for c in near)
    return free and _takes(net, gate) and all(digs(net.m, c) for c in gate.beside())


def _takes(net, gate):
    """Whether the game would let her build the two there, as far as the map tells; what stands already is no matter."""
    m = net.m
    for kind, _, corner in gate.buildings():
        if stands(m, kind, corner):
            continue
        site, bridge = square(corner, SIDE), kind == ways.BRIDGE
        heights, refused = (
            [m.height[c] for c in site],
            NO_HOUSE & ~ways.MOAT if bridge else NO_HOUSE,
        )
        if len(site) < SIDE * SIDE or any(
            m.number[c] or m.logic[c] & refused or net.what[c] == WOODS for c in site
        ):
            return False
        if max(heights) - min(heights) > UNEVEN or (bridge and max(heights) > LOW):
            return False
    return True


def _led(net, gate, inside, keep, old=None):
    """The line that meets the gate on both sides, or None; if there is one, one that leaves the shortest way from
    before the gate into the land outside free. `old`: (a line, the cells it holds) - outside of WINDOW tiles around
    the gate that one stays."""
    before = gate.block(range(-2 * WINDOW, 1), range(-2 * WINDOW, 2 * WINDOW + 1))
    hold = (inside - before) | keep | gate.block(range(1, gate.depth + 3), range(-6, 7))
    beyond = net.outside | gate.block((-1,), ACROSS)
    new, window, rest = gate.takes(), None, set()
    if old:
        wall, within = old
        middle = tile_of(gate.at(SIDE, 0))
        inner, window = square(middle, 1, WINDOW - 1), square(middle, 1, WINDOW)
        edge, rest = window - inner, wall - inner
        new.update((c, CORNER if net.what[c] == FREE else CLOSED) for c in edge & wall)
        hold |= edge & within
        beyond |= edge - within
    was = net.put(new)
    way = path(net.walk, [gate.at(-1, 0)], net.outside, hold | rest)
    found = line(net, hold, beyond.union(way), window) if way else None
    if way and found is None:
        found = line(net, hold, beyond, window)
    net.put(was)
    return None if found is None else rest | found


def _leads(net, gate, home, wall):
    """Whether one gets to her door from behind the gate and out into the land from before it when all of it stands. One
    goes through a gate over a single tile on either side: a shrub or a rock there is enough to shut it for good."""
    step = walk(laid(net.m, dict.fromkeys(wall, WALL), gate.beside(), gate))
    out, in_ = path(step, [gate.at(-1, 0)], net.outside), path(step, [gate.at(gate.depth, 0)], home)
    return out is not None and in_ is not None


# ---- what is built


def stands(m, kind, corner):
    """Whether a building of this type stands with its corner on this very tile."""
    c = cell(corner)
    return m.kind[c] == kind and m.stands[m.number[c]][1][0] == c


def high(m, c):
    """Whether a high wall stands there, a high crenel or a gatehouse, or the stockpile lies there: a crenel laid straight
    beside it is a high one. source: 0x004F8900"""
    return m.logic[c] & (ways.WALL | LOW_WALL) == ways.WALL


def laid(m, walls=None, moat=(), gate=None, shut=()):
    """A copy of the map with these things on it. `walls`: {cell: which}. A crenel is a high one if anything high stands
    straight beside it, and so are those beside that. The bridge is down, the gate shut, and so are those the cells in
    `shut` belong to."""
    new = ways.Ways()
    for name in ("link", "logic", "height", "number", "kind"):
        setattr(new, name, getattr(m, name)[:])
    new.tick, new.stands, new.owner, new.passage = (
        m.tick,
        dict(m.stands),
        dict(m.owner),
        dict(m.passage),
    )
    new._shut(shut)
    for c, which in (walls or {}).items():
        new.logic[c] = new.logic[c] & ~(ways.TREE | REAL_TREE | PLANNED) | ways.WALL | SHOWS[which]
        new.height[c] = min(255, new.height[c] + TALL[which])
    for c in moat:
        new.logic[c] = new.logic[c] & ~PLANNED | ways.MOAT
        new.height[c] = 0
    changed = {*(walls or ()), *moat, *shut}
    if gate:
        first = max([0, *new.stands, *new.owner]) + 1
        for number, (kind, _, corner) in enumerate(gate.buildings(), first):
            if not stands(new, kind, corner):
                changed.update(new._lay(number, kind, corner, 0))
        for c in gate.water():
            new.height[c] = 0
    crenels = {c for c, which in (walls or {}).items() if which == CRENEL}
    tall = [c for c in crenels if any(high(new, c + off) for off in STRAIGHT)]
    for c in flood(lambda c: [c + off for off in STRAIGHT if c + off in crenels], tall):
        new.logic[c] &= ~LOW_WALL
        new.height[c] = min(255, new.height[c] + TALL[HIGH_WALL] - TALL[WALL])
    for c in {c + off for c in changed for off in AROUND}:
        new._relink(c)
    return new


def opened(m, gate=None):
    """A copy of the map on which all gates stand open and all bridges are down. A gate leads straight on over the
    middle of two of its sides. Of which two, the map tells only while it is open; else those with a bridge before
    them, or all that have open ground before both. `gate`: one of which it is known."""
    new = laid(m)
    down = [c for kind, cells in m.stands.values() if kind == ways.BRIDGE for c in cells]
    for c in down:
        new.logic[c] &= ~ways.MOAT
    for c in around(down, 1):
        new._relink(c)
    for kind, cells in m.stands.values():
        if kind not in ways.GATES:
            continue
        middle, half = cells[len(cells) // 2], ways.SIDE[kind] // 2
        sides = {d: [(middle + half * OFF[e], e) for e in (d, d + 4)] for d in (0, 2)}
        before = {d: [c + OFF[e] for c, e in sides[d]] for d in sides}
        if gate and middle == gate.at(gate.depth - 1 - half, 0):
            leads = [gate.out % 4]
        else:
            leads = [d for d in sides if all(c in m.passage for c, _ in sides[d])]
            leads = leads or [
                d for d in sides if any(new.kind[c] == ways.BRIDGE for c in before[d])
            ]
            leads = leads or [
                d for d in sides if all(new.link[c] and not m.logic[c] & NO_WAY for c in before[d])
            ]
        for c, e in (side for d in leads for side in sides[d]):
            for place, to in ((c, e), (c + OFF[e], (e + 4) % 8)):
                new.passage[place] = new.passage.get(place, 0) | 1 << to
                new._relink(place)
    return new


def course(a, b):
    """The tiles of a drag as the game lays them: slanted until it is in line with its end, then straight.
    source: placeWalls 0x00502F30"""
    (x, y), (to_x, to_y) = a, b
    tiles = [(x, y)]
    while (x, y) != (to_x, to_y):
        x += (to_x > x) - (to_x < x)
        y += (to_y > y) - (to_y < y)
        tiles.append((x, y))
    return tiles


def drags(cells, most=DRAG):
    """Cells as drags of at most so many tiles: [the tiles of each, as the game lays them]; none lies beside them."""
    left, found = set(cells), []

    def near(c):
        return [c + off for off in (*STRAIGHT, *OFF[1::2]) if c + off in left]

    while left:
        chain = [min(left, key=lambda c: (len(near(c)), c))]
        left.discard(chain[0])
        while near(chain[-1]):
            chain.append(near(chain[-1])[0])
            left.discard(chain[-1])
        chain = [tile_of(c) for c in chain]
        while chain:
            for n in range(min(most, len(chain)), 0, -1):
                a, b = chain[0], chain[n - 1]
                fit = next((t for t in (course(a, b), course(b, a)) if {*t} == {*chain[:n]}), None)
                if fit:
                    break
            found.append(fit)
            chain = chain[n:]
    return found


def brushes(m, wanted, strip=()):
    """The strokes of the moat brush, 3 x 3 tiles each, after which of the strip the wanted cells are marked and no
    others: [(tile, 0 to mark or 1 to take back)], and the wanted cells no stroke fits."""

    def block(c):
        return [c + off for off in AROUND]

    def middles(c):
        """The strokes that reach this cell: the game takes none with its middle on the border of the map (TRIED)."""
        return [o for o in block(c) if not m.logic[o] & ways.BORDER]

    def back(c):
        """The strokes that take back this cell and none of the wanted ones."""
        return [o for o in middles(c) if wanted.isdisjoint(block(o))]

    spoilt = {c for c in strip if m.logic[c] & PLANNED and c not in wanted and digs(m, c)}
    good, strokes, bare = {}, [], set()
    for c in sorted(spoilt):
        if c not in bare and not back(
            c
        ):  # between wanted ones: some of those are taken back with it
            o = min(middles(c), key=lambda o: len(wanted.intersection(block(o))))
            strokes.append((tile_of(o), 1))
            bare.update(block(o))
    spoilt -= bare

    def new(c):
        return digs(m, c) and (c in bare or not m.logic[c] & PLANNED)

    left = {c for c in wanted if new(c)}
    for o in {o for c in left for o in middles(c)}:
        wrong = [c for c in block(o) if new(c) and c not in wanted]
        if all(map(back, wrong)):
            good[o] = wrong
    for c in sorted(left):
        fit = [o for o in middles(c) if o in good]
        if c in left and fit:
            o = max(fit, key=lambda o: (len(left.intersection(block(o))), -len(good[o])))
            strokes.append((tile_of(o), 0))
            left -= {*block(o)}
            spoilt.update(good[o])
    while spoilt:
        o = max(back(min(spoilt)), key=lambda o: len(spoilt.intersection(block(o))))
        strokes.append((tile_of(o), 1))
        spoilt.difference_update(block(o))
    return strokes, left


class Ring:
    """What `plan` found. It holds the plan alone: what stands of it is read from the map each time.

    `gate`: the Gate, or None - her own gates lead out already, or there is no room for one (then `places` is 0, and
    the last part had better stay away: it is the gap by which her people get out). None is put onto a wall that stands;
    `line`: {cell: (which wall, how high its top is)}, also of what stands already; `strip`: the cells of the moat,
    `first`: those of them right behind the wall; `second`: the same as `line` of the second wall; `holes`: the
    tiles right behind the wall where neither can be, or where her people need the way: there one gets in over a broken
    wall;
    `within`: the cells her people get to while the gate is shut; `left_out`: of `rects` those it does not have to go
    around, for want of reach or of a free tile all around them - one of them may lie inside all the same;
    `wishes`: for each wish (whether it lies inside, how many more tiles of wall that takes); `built`: the map when
    all of it stands but the moat is only dug beside the bridge, this gate shut and every other one open; `done`: that
    with all of the moat dug and the second wall, too."""

    def parts(self, m, *, rules=None):
        """What does not stand yet, or no longer whole: [Part], to be laid in this order. First comes what is worth
        most: the gap by which the nearest enemy gets to her the soonest. The same drag again costs only what is missing
        in it. Of several crenels in a row some come up only when the others stand: ask again, a tick later at least,
        until it is []."""
        active_rules = getattr(self, "rules", None) if rules is None else rules
        gate_stone, bridge_wood = building_costs_for_rules(active_rules)
        found = []
        for which in (WALL, HIGH_WALL):
            due = drags(self._due(m, self.line, which))
            found += [(min(self.worth[cell(t)] for t in tiles), which, tiles) for tiles in due]
        turn = {cell(t): worth for worth, _, tiles in found for t in tiles}
        if self.gate:
            worth = self.worth[cell(self.gate.front)]
            for kind, what, corner in self.gate.buildings():
                if not stands(m, kind, corner):
                    found.append((worth, what, [corner]))
                    turn.update(dict.fromkeys(self.gate.house() if what == "gate" else (), worth))
            beside = sorted(tile_of(c) for c in self.gate.beside() if digs(m, c))
            if beside:
                found.append((worth, "moat", beside))
        come, wait = self._crenels(m, self.line, turn)
        found += [(self.worth[c], CRENEL, [tile_of(c)]) for c in come]
        # of equal worth the walls stay first, then gate, bridge and moat; a crenel comes after the wall beside it
        found.sort(key=lambda part: turn[cell(part[2][0])] if part[1] == CRENEL else part[0])
        parts, rest = [], min((self.worth[c] for c in wait), default=MANY)
        behind = drags(self._due(m, self.second, HIGH_WALL))
        behind.sort(
            key=lambda tiles: min(
                self.worth[c] for c in around(map(cell, tiles), 1) & self.line.keys()
            )
        )
        turn.update((cell(t), 0) for tiles in behind for t in tiles)
        last = [(HIGH_WALL, tiles) for tiles in behind]
        come, more = self._crenels(m, self.second, turn, come)
        last += [(CRENEL, [tile_of(c)]) for c in come]
        last = [
            self._part(
                what,
                tiles,
                None if rest >= MANY else rest,
                "second",
                gate_stone=gate_stone,
                bridge_wood=bridge_wood,
            )
            for what, tiles in last
        ]
        for worth, what, tiles in reversed(found):
            parts.append(
                self._part(
                    what,
                    tiles,
                    None if rest >= MANY else rest,
                    gate_stone=gate_stone,
                    bridge_wood=bridge_wood,
                )
            )
            rest = min(rest, worth)
        parts = parts[::-1] + last
        if not parts and (wait := wait or more):
            # nothing will ever stand where these could lean on it, a tree has come up there: one of them comes up all the
            # same, plain if it has to, and the others lean on that
            hold = {
                c
                for c in wait
                if any(m.logic[c + off] & (ways.WALL | ways.STOCK) == ways.WALL for off in STRAIGHT)
            }
            c = min(wait, key=lambda c: (c not in hold, odd(c), c))
            parts = [
                self._part(
                    CRENEL if c in hold else WALL,
                    [tile_of(c)],
                    None,
                    gate_stone=gate_stone,
                    bridge_wood=bridge_wood,
                )
            ]
        return parts

    def price(self, m, *, rules=None):
        """(stone, wood) for all that does not stand yet, or no longer whole: more than `parts` asks for at once as long
        as crenels wait for others."""
        active_rules = getattr(self, "rules", None) if rules is None else rules
        gate_stone, bridge_wood = building_costs_for_rules(active_rules)
        due = [
            which
            for walls in (self.line, self.second)
            for which in TALL
            for _ in self._due(m, walls, which)
        ]
        stone, wood = sum(PRICE[which] for which in due), 0
        for kind, _, corner in self.gate.buildings() if self.gate else ():
            if not stands(m, kind, corner):
                stone, wood = (
                    stone + gate_stone * (kind in ways.GATES),
                    wood + bridge_wood * (kind == ways.BRIDGE),
                )
        return stone, wood

    def _crenels(self, m, walls, turn, before=()):
        """([those of these crenels that come next, in this order], {those that have to wait for another look}).
        `turn`: {cell: what stands for its place among the parts} of the walls that come before them; they are added.
        `before`: the crenels among those. The game takes one only straight beside a wall or a gatehouse, and it is as
        high as that. Its merlon it gets at once where x + y is odd; elsewhere a moment later, and only as long as it is
        not the middle one of three in a row. So an odd one waits while it would shut in an even one that is not on the
        map yet; and one that is to be high waits while it would come up low, beside a low wall and nothing high as yet.
        source: placeWalls 0x00502F30 with 0x004F8900, validateWallBuildPath 0x005029D0 with 0x004F8640, updateGfxLayer
        0x00509180; the merlons are so with 4,052 of the 4,058 crenels of 135 maps and saved games, the other six are
        half shot down (r21)"""
        both = {**self.second, **self.line}
        late, wait, come = self._due(m, both, CRENEL), self._due(m, walls, CRENEL), []
        tall = late | self._due(m, both, HIGH_WALL) | (self.gate.house() if self.gate else set())
        tall = {c for c in tall if high(self.done, c)}

        def firm(c):
            return c in turn or m.logic[c] & (ways.WALL | ways.STOCK) == ways.WALL

        def held(c):
            near = [c + off for off in STRAIGHT]
            low = any(firm(n) and n not in tall for n in near) and not any(high(m, n) for n in near)
            past = [c + 2 * off for off in STRAIGHT if c + off in late]
            shuts = odd(c) and any(n in come or n in before or m.logic[n] & CRENELLED for n in past)
            return shuts or low and c in tall and not tall.isdisjoint(near)

        for _ in range(len(wait) + 1):
            ready = [c for c in wait if not held(c) and any(firm(c + off) for off in STRAIGHT)]
            if not ready:
                return come, wait
            c = min(ready, key=lambda c: (self.worth.get(c, MANY), c))
            turn[c] = max(
                self.worth.get(c, 0), min(turn.get(c + off, 0) for off in STRAIGHT if firm(c + off))
            )
            come.append(c)
            wait.discard(c)
        return come, wait

    def _part(self, what, tiles, later, kind="wall", *, gate_stone=None, bridge_wood=None):
        start, end, n = tiles[0], tiles[-1], len(tiles)
        if what == "gate":
            g_stone = GATE_STONE if gate_stone is None else gate_stone
            return Part(what, *GATE[self.gate.out % 4], start, end, 1, g_stone, 0, later)
        if what == "bridge":
            b_wood = BRIDGE_WOOD if bridge_wood is None else bridge_wood
            return Part(what, BRIDGE, (self.gate.out + 4) % 8, start, end, 1, 0, b_wood, later)
        if what == "moat":
            return Part(what, MOAT, 0, start, end, n, 0, 0, later)
        return Part(kind, what, 0, start, end, n, n * PRICE[what], 0, later)

    def _due(self, m, walls, kind):
        """The cells on which one of these walls is to be of this kind and does not stand."""
        return {
            c
            for c, (which, top) in walls.items()
            if which == kind and not self._stands(m, c, which, top)
        }

    def _stands(self, m, c, which, top):
        lies = m.logic[c]
        if m.number[c]:
            return m.kind[c] in ways.CORNERS
        if lies & ways.TREE and (lies & REAL_TREE or c in self.trees):
            return True  # as long as the tree does
        if which == CRENEL:  # over a plain wall that is whole the game lays none
            top += _tall(lies) - TALL[CRENEL]
        return lies & ways.WALL and m.height[c] >= min(255, top)

    def shut(self, m):
        """The cells of her gates that stand on this map: to an enemy they are shut."""
        return set().union(*self._gates(m))

    def _gates(self, m):
        gates = [(n, cells) for n, (kind, cells) in m.stands.items() if kind in ways.GATES]
        return [cells for n, cells in gates if m.owner.get(n) in (None, *self.team)]

    def _roofs(self, m):
        """The cells of those that lead inside: from up there an enemy may take them."""
        return set().union(
            *(cells for cells in self._gates(m) if not self.within.isdisjoint(around(cells, 1)))
        )

    def leaks(self, m):
        """Where one gets in on this map while her gates are shut: [the tiles of the gaps]; []: the ring is closed. A gap
        behind which the moat is dug is none; a tile somebody took out of `strip` (dig) is ground like any other. Who has
        stepped from a cliff onto a crenel of the second wall whose merlon came late (loose) is not inside yet: he has to
        get down from it, too."""
        shut, step = self.shut(m), loose(m)

        def steps(c):
            return [n for n in step(c) if n not in shut]

        starts = [c for c in self.edge if c not in self.second]
        gaps = flood(lambda c: steps(c) if c in self.within else (), starts).keys() - self.within
        return sorted(tile_of(c) for c in gaps if path(steps, [c], self.beyond, self.within))

    def climbs(self, m):
        """Where an assassin gets in on this map while her gates are shut: [the first tile inside, or the one on which
        he gets onto the roof of a gate that leads inside]; []: nowhere. From the ground he gets onto any wall straight
        beside him, however high it stands - at the edge of a cliff even from the foot of that -, along on top of walls
        about as high, onto every gate or tower beside one, and down again. A moat that is dug stops him, a merlon does,
        and so does a high wall right behind the low one, unless their tops lie level or he gets at the high one from
        elsewhere. Of a merlon that may have come late it is taken for granted that he still steps onto it from beside
        (loose): on a map read from the game that names a place too many now and then, never one too few. It follows
        him over the land she may build on, no further out (field).
        source: 0x00498400 with 0x00497280 (read)"""
        there, inside = laid(m, shut=self.shut(m)), self.within | self._roofs(m)
        return sorted({tile_of(n) for _, n in self._entered(there, climb(there), inside, self.rim)})

    def _entered(self, m, step, inside, more=()):
        """[(cell, cell inside)]: the steps that lead inside from the land outside, and from `more` cells, over whatever
        stands between."""
        new, starts = self.field - self.beyond, [c for c in (*self.shore, *more) if m.link[c]]
        out = flood(lambda c: [n for n in step(c) if n in new], starts, inside)
        return [(c, n) for c in out for n in step(c) if n in inside]

    def dig(self, m, men=0):
        """The strokes of the moat brush that are due on this map: [(tile, 0 to mark or 1 to take back)]. `men`: how
        many people dig. First the tiles beside the bridge, which close the ring, then a row right behind the wall,
        then the rest; the next of these as soon as what is left keeps fewer busy. source: reckoned by the game's rule
        who digs where (r11) - three castles, 6 to 55 people: so the row stands all around in 36 to 54 of 100 of the
        time that takes with everything marked at once, and all of it takes 4 to 58 of 100 longer.
        What nobody gets to bears no mark: tiles beyond an old gate of hers while that is shut, or a few between wall
        and bridge once the tiles beside it are dug (2 to 12 of them at 5 of 542 castles). A tile without a mark
        (PLANNED) after its stroke the game refuses for good - some rocks the map does not show. Take it out of
        `strip`, or it comes up again and again."""
        due = {c for c in self.strip if digs(m, c)}
        if due:
            within = getattr(self, "within", None)
            bound = within | getattr(self, "taken", self.strip) if within is not None else None
            link, look = m.link, ways.CLOCKWISE
            land = set(self.home)
            need = (set(self.edge) | due) - land
            rem = len(need)
            todo = deque(land)
            escape = []
            pop, push = todo.popleft, todo.append
            if rem:
                if bound is not None:
                    while todo and rem:
                        c = pop()
                        for off in look[link[c]]:
                            other = c + off
                            if other not in land:
                                if other in bound:
                                    land.add(other)
                                    if other in need:
                                        rem -= 1
                                        if not rem:
                                            break
                                    push(other)
                                else:
                                    escape.append(other)
                else:
                    while todo and rem:
                        c = pop()
                        for off in look[link[c]]:
                            other = c + off
                            if other not in land:
                                land.add(other)
                                if other in need:
                                    rem -= 1
                                    if not rem:
                                        break
                                push(other)
            banks = [c for c in (*self.edge, *due) if c in land]
            reach = due & flood(lambda c: self._water(m, c, due), banks).keys()
            if reach != due and escape and rem:
                for other in escape:
                    if other not in land:
                        land.add(other)
                        if other in need:
                            rem -= 1
                            if not rem:
                                break
                        push(other)
                while todo and rem:
                    c = pop()
                    for off in look[link[c]]:
                        other = c + off
                        if other not in land:
                            land.add(other)
                            if other in need:
                                rem -= 1
                                if not rem:
                                    break
                            push(other)
                banks = [c for c in (*self.edge, *due) if c in land]
                reach = due & flood(lambda c: self._water(m, c, due), banks).keys()
            due = reach
        beside = self.gate.beside() if self.gate else set()
        for part in (due & beside, due & (beside | self.first), due):
            strokes, none = brushes(m, part, self.strip)
            if (len(part) - len(none)) * CROWD > men:
                break
        return strokes

    def _water(self, m, c, more):
        """The tiles around this one that are dug, or among these."""
        return [n for n in (c + off for off in OFF) if m.logic[n] & ways.MOAT or n in more]

    def marked(self, m):
        """The cells of its moat that are marked and not dug yet."""
        return {c for c in self.strip if m.logic[c] & PLANNED and digs(m, c)}

    def orders(self, m, idle, busy=()):
        """The orders to dig for those who have nothing to do: {the tile to name: [who]}. `idle`: {who: the tile he is
        on}, only who stands about (state 1 or 2): one who digs or is between two tiles (124, 0) blocks his tile when
        he is sent away. `busy`: the tiles at which the others dig or to which they walk. Everybody gets as many marked
        tiles for himself as there are for each: the nearest one nobody has yet, and those around it. So few come to
        the same tile, and nobody stands idle because he wants one he finds no way to: one on which a tree has grown
        since - the game takes no mark back under it -, or an island, dug all around: to that he is sent by the bank of
        its water. Whoever is not named is not needed any more: at most CROWD dig at a tile, the nearest ones."""
        marks = self.marked(m)
        most = CROWD * len(marks) - len(busy)
        if most <= 0:
            return {}
        if most < len(idle):
            near = sorted(
                (min(apart(tile_of(c), here) for c in marks), who) for who, here in idle.items()
            )
            idle = {who: idle[who] for _, who in near[:most]}
        land, sent, free = flood(walk(m), self.home), {}, set()
        share = -(-len(marks) // max(1, len(idle) + len(busy)))

        def take(tile):
            """The free tile nearest to this one; it and those around it are free no longer."""
            free.update(() if free else marks)
            goal = min(free, key=lambda c: (apart(tile_of(c), tile), c))
            near = tile_of(goal)
            free.difference_update(
                heapq.nsmallest(share, free, key=lambda c: (apart(tile_of(c), near), c))
            )
            return goal

        for tile in busy:
            take(tile)
        for who, here in idle.items():
            goal = take(here)
            goal = (path(lambda c: self._water(m, c, land), [goal], land) or [goal])[0]
            sent.setdefault(tile_of(goal), []).append(who)
        return sent

    def clear(self, corner, side):
        """Whether a house with so many tiles a side would stand inside, off the wall, the moat and the way to the
        gate."""
        site = square(corner, side)
        return (
            not site.isdisjoint(self.within)
            and site.isdisjoint(self.beyond)
            and site.isdisjoint(self.taken)
        )

    def strays(self, m, workers, table, trees=()):
        """Her workplaces whose people have to go out by the gate: {number of the workplace: the tile they go to}. The
        game takes a worker away who finds no way, and he finds none while the gate is shut. `workers`: [(unit type,
        number of his workplace)]; `table` and `trees` as Ways.errands takes them."""
        found = {}
        for kind, workplace in workers:
            errands = m.errands(kind, workplace, table, trees)
            if errands:
                for tiles in ([errands["work"]], errands["fetch"], errands["bring"]):
                    if tiles and self.within.isdisjoint(map(cell, tiles)):
                        found[workplace] = tiles[0]
        return found


# ---- the plan


def plan(
    m,
    door,
    rects,
    me,
    team,
    foes,
    trees,
    gate="far",
    wishes=(),
    more=0,
    room=ROOM,
    width=WIDTH,
    *,
    rules=None,
):
    """The ring around what is hers, or None where there is none: an opponent stands at her very door, the Gate given
    cannot stand there or no line leads to it, or the map was never read.

    `m`: the map of ways, with her buildings on it (Ways.read, Ways.build); `door`: the tile in front of her keep's
    door - it only counts where the map does not show that door (doorway); `rects`: what has to lie inside besides the
    door and the keep, standing or planned - [(x, y, tiles a side)]; what is out of reach is in Ring.left_out
    afterwards. `me`: her number; `team`: those of her side; `foes`: a tile at each opponent's keep, from there his
    people come; `trees`: real_trees(...) - some of them look like shrubs on the map, and a single one makes the game
    refuse the whole drag of a wall. `wishes`: what may lie inside - [[tiles]], each taken in turn when the wall gets
    no more than `more` tiles longer by it (deposits). `gate`: "far" - where the enemies walk longest, "near" - where
    they come first, a tile - as near to it as possible, a Gate - this one, None - none."""
    door, centre = doorway(m, me) or (door, door)
    ring, net = Ring(), Net(m, centre, me, {me, *team}, trees)
    m, ring.team, ring.trees, ring.rules = net.m, {me, *team}, net.trees, rules
    ring.home = home = [c for c in square(door, 1, 1) if c in net.steps and c not in net.outside]
    tight = around(net.outside, 1)
    if not home or cell(door) in tight:
        return None
    if gate and not isinstance(gate, str) and len(gate) == len(Gate._fields):
        gate = Gate(
            tuple(gate[0]), *gate[1:]
        )  # one that was written down comes back as a plain list
        if not _takes(net, gate):
            return None
    far = grown(net.outside, width + 1)
    keeps = [
        cells
        for n, (kind, cells) in m.stands.items()
        if kind in ways.KEEPS and m.owner.get(n) == me
    ]
    keeps = [(*tile_of(cells[0]), ways.SIDE[m.kind[cells[0]]]) for cells in keeps]
    rects = dict.fromkeys((*map(tuple, rects), *keeps))
    ring.left_out, cores = [], set(home) - tight
    for x, y, side in rects:
        core = square((x, y), side, 1)
        if core & tight or any(apart(tile_of(c), centre) >= net.far for c in core):
            ring.left_out.append((x, y, side))
        else:
            cores |= core & net.steps.keys()
    held = _hold(net, cores, home, tight, far, room, width)
    wall = line(net, held[0], net.outside)
    if wall is None:
        return None
    ring.wishes = []
    for wish in wishes:
        core = {c for c in map(cell, wish) if c in net.steps and c not in far}
        new = _hold(net, held[2] | core, home, tight, far, room, width)
        longer = line(net, new[0], net.outside) if core else None
        costs = None if longer is None else len(longer) - len(wall)
        takes = costs is not None and costs <= more
        ring.wishes.append((takes, costs))
        if takes:
            held, wall = new, longer
    inside, keep, cores = held
    ring.left_out += [
        r for r in rects if r not in ring.left_out and not square(r[:2], r[2], 1) & cores
    ]
    starts = {c for foe in foes for c in square(foe, 1, 1)}, net.outside
    ring.gate, ring.places = gate if isinstance(gate, Gate) else None, 0
    if ring.gate:
        wall = _led(net, ring.gate, inside, keep)
        if wall is None or not _leads(net, ring.gate, home, wall):
            return None
    elif gate and net.outside.isdisjoint(flood(net.through, cores, wall)):
        ring.gate, wall = _gate(ring, net, wall, inside, keep, cores, starts, gate)
    if ring.gate:
        net.put(ring.gate.takes())
    merlons, plain = set(), set()
    for _ in range(MAX_MERLON_ITERS):
        _finish(ring, net, wall, cores, width, merlons, plain)
        if not ring.within:
            return None
        new, props, stay = _merlons(ring, net, cores, plain)
        if new <= merlons and not props and not stay:
            break  # else one of the three has grown, and none of them can without end
        merlons, wall, plain = (merlons | new) - stay, wall | props, plain | stay
    _weigh(ring, m, starts, [c for c in cores if ring.built.link[c]])
    return ring


def _hold(net, cores, home, tight, far, room, width):
    """(What the line has to go around, what it has to keep its distance from, the cores one can get to)"""

    def ground(cells, most):
        return flood(net.level, cells, most=most).keys() - far

    def step(c):
        return [n for n in net.through(c) if n in inside or n in net.gates]

    keep = cores | ground(cores, width + 1)
    inside = keep | ground(cores, room - 1)
    blob = {}
    for _ in range(max(64, len(cores) + 16)):  # bounded obstacle-expansion loop
        blob = flood(step, home)
        way = path(net.through, blob, cores - blob.keys(), tight)
        if not way:
            break
        lane = flood(net.level, way, tight, width + 2).keys()
        inside |= lane
        keep |= lane
    blob = blob.keys()
    return inside & blob, keep & blob, cores & blob


def _ways_in(land, closed, cells, starts, lives):
    """{cell: how long the shortest way of an enemy to her is that crosses it}. `closed`: the land with a wall on each
    of these cells. The ways begin at the doors of the enemies' keeps, or where none leads from there to her - their
    own castles are shut, too - at the edge of her land: `starts` holds both."""
    look, come = walk(land), distances(closed, lives)
    for doors in starts:
        out = distances(closed, doors)
        # and land to which nothing leads but these cells: a clearing behind trees
        gaps = flood(
            lambda c, out=out: [n for n in look(c) if n not in out and n not in come], cells
        ).keys()
        found = through(land, gaps, out, come)
        if not found.keys().isdisjoint(cells):
            return found
    return {}


def _gate(ring, net, wall, inside, keep, cores, starts, where):
    """The place for the gate, and the line that leads to it; (None, the old line) if there is none. A gate with a
    bridge in the line is best, then one some tiles off it, then a gate alone: a bridge stands on low ground only."""
    if path(net.step, ring.home, net.outside) is None:
        return None, wall  # nobody gets out as it is, water or trees shut her in
    land = laid(net.m, shut=ring.shut(net.m))
    longs = _ways_in(land, laid(land, dict.fromkeys(wall, WALL)), wall, starts, cores)
    within = flood(net.walk, inside, wall).keys()

    def rank(c):
        if where in ("far", "near"):
            return (-longs[c] if where == "far" else longs[c]) if c in longs else MANY
        return apart(tile_of(c), where)

    ranked = sorted((rank(c), c) for c in wall)

    def aside(off):
        """[(the best rank of the tiles of the line so near to it, a tile where a gate may stand)]"""
        near = {}
        for far, c in ranked:
            near.update(
                dict.fromkeys(
                    [n for n in around([c], off) if n in net.steps and n not in near], far
                )
            )
        return [(far, tile_of(c)) for c, far in near.items() if net.what[c] == FREE]

    for bridge, off in ((bridge, off) for bridge in (True, False) for off in ASIDE):
        places = [(far, Gate(tile, d, bridge)) for far, tile in aside(off) for d in (0, 2, 4, 6)]
        if not off:
            places = [
                (far, g) for far, g in places if g.at(-1, 0) not in within and g.at(1, 0) in within
            ]
        places = sorted((far, gate) for far, gate in places if fits(net, gate, cores))
        ring.places = ring.places or len(places)
        best = None
        for n, (_, gate) in enumerate(places[:: max(1, len(places) // SPREAD)]):
            if best and n >= TRIES:
                break
            new = _led(net, gate, inside, keep, (wall, within))
            if (
                new
                and (best is None or len(new) < len(best[1]))
                and _leads(net, gate, ring.home, new)
            ):
                best = gate, new
                if len(new) <= len(wall) + 2:
                    break
        if best:
            return best
    return None, wall


def _finish(ring, net, wall, cores, width, merlons, plain):
    """Work out the rest of the ring from its line and its gate. `merlons`: which of its walls get one, `plain`: on
    which of them the game lays none."""
    m, gate = net.m, ring.gate
    beside = gate.beside() if gate else set()
    wood = {
        c for c in wall if net.what[c] == WOODS
    }  # once it is felled a crenel comes there if a wall holds it
    held = {c for c in wood if any(c + off in wall and c + off not in wood for off in STRAIGHT)}
    kinds = {c: HIGH_WALL if c in net.high else CRENEL if c in held else WALL for c in wall}
    kinds.update(dict.fromkeys(merlons & wall, CRENEL))
    fresh = {c: which for c, which in kinds.items() if net.what[c] != WOODS}
    was = net.put(
        {c: CORNER if c in fresh else CLOSED for c in wall}
    )  # nobody squeezes through between two of them
    inner, outer = flood(net.walk, cores).keys(), flood(net.walk, net.outside)
    rim = {
        c + off
        for c in outer
        for off in STRAIGHT
        if net.what[c + off] == CORNER and net.wall(c + off)
    }
    ring.line = {c: (which, m.height[c] + TALL[which]) for c, which in kinds.items()}
    ring.line.update({c: _made(m, c) for c in rim})
    ring.built = built = laid(m, fresh, beside, gate)
    step, shut = walk(built), ring.shut(built)
    lives = [c for c in cores if built.link[c]]
    ring.within = set(flood(step, lives, shut | net.outside))
    beyond = [c for c in net.outside if built.link[c]]
    ring.beyond = set(
        flood(lambda c: [n for n in step(c) if n in net.steps], beyond, ring.within | shut)
    )
    ring.shore = [c for c in ring.beyond if any(c + off not in ring.beyond for off in OFF)]
    ring.field, ring.rim = net.field, net.field - square(net.centre, 1, net.far)
    # the moat, and the second wall where there can be none
    lane = gate.block(range(-1, gate.depth + 1), ACROSS) if gate else set()
    front = ring.line.keys() - net.behind
    ring.strip = (around(front, width) & inner) - cores - lane | beside
    band = around(front, 1) & inner
    dry = [c for c in band & ring.strip if net.what[c] == FREE and not digs(m, c)]
    seconds = {c: CRENEL if c in merlons else HIGH_WALL for c in dry}
    if not plain.isdisjoint(seconds):
        both = laid(built, seconds, shut=shut)
        for _, c in ring._entered(both, walk(both), ring.within):
            if (
                c in plain
            ):  # one steps onto it from a cliff outside, or off the roof of a mate's keep: better none
                seconds.pop(c, None)
    ring.second = {c: (which, m.height[c] + TALL[which]) for c, which in seconds.items()}
    ring.strip -= ring.second.keys()
    _reachable(ring, cores, band)
    moat = {c for c in ring.strip if digs(m, c)}
    safe = flood(walk(m), [c for c in cores if m.link[c]], moat | ring.second.keys() | shut)
    ring.holes = sorted(tile_of(c) for c in band if c in safe)
    ring.first = band & ring.strip
    ring.taken = ring.line.keys() | ring.strip | ring.second.keys()
    inland = ring.within - ring.strip
    ring.edge = [c for c in inland if any(c + off not in inland for off in OFF)]
    if gate:
        ring.taken |= gate.block(range(-1, gate.depth + 3), range(-3, 4))
    seconds = {c: which for c, (which, _) in ring.second.items()}
    ring.done = laid(built, seconds, [c for c in ring.strip if digs(built, c)], shut=shut)
    net.put(was)


def _tall(lies):
    """How high above the ground the top of a wall with these bits lies, while it is whole. source: placeWalls
    0x00502F30 with 0x004F8900 - a crenel is eight higher than a low wall, or than a high one if one stands beside it"""
    return TALL[WALL if lies & LOW_WALL else HIGH_WALL] + (
        TALL[CRENEL] - TALL[WALL] if lies & CRENELLED else 0
    )


def _made(m, c):
    """(Which wall stands on a tile, how high its top is); that of a crenel as if it stood beside low ones."""
    lies = m.logic[c]
    which = CRENEL if lies & CRENELLED else WALL if lies & LOW_WALL else HIGH_WALL
    return which, m.height[c] - _tall(lies) + TALL[which]


def _merlons(ring, net, cores, plain):
    """(Which tiles of the two walls are to bear a merlon, new tiles of wall that takes, which stay plain for it): where
    an assassin gets in when all of it stands and is dug - from up there he gets down behind the wall, onto the roof of
    a gate or onto the second wall. Onto a crenel whose merlon comes later one still steps from the tops beside it
    (loose), so these are to bear one, too. The game lays a crenel only straight beside a wall or a gatehouse. Where
    neither is, as past a slanted step, there comes one more tile of wall: a high one behind it, onto which nobody walks
    from the low ones, or a low one before it - but none that shuts anything off from her people, none before the door
    of a house or an older gate of hers, and none in the water beside her bridge. Where there is no room for that
    either, one tile of the row stays as it is, and he gets in over that one alone. `plain`: those of which that is
    known."""
    there, (own, water) = (
        ring.done,
        (ring.gate.takes(), ring.gate.beside()) if ring.gate else ({}, set()),
    )
    doors = cores | around(net.gates - own.keys(), 1) | water
    walls = {
        c: which
        for c, (which, _) in (*ring.second.items(), *ring.line.items())
        if net.what[c] != WOODS
    }
    new = {c for c in walls if c not in plain and not net.wall(c)}
    inside = ring.within | ring.second.keys() | ring._roofs(there)
    step = climb(there)
    entered = ring._entered(there, step, inside, ring.rim)
    late = {
        c for pair in entered for c in pair if walls.get(c) == CRENEL
    }  # one steps onto it for all its merlon
    left = {n if n in new else c for c, n in entered if late.isdisjoint((c, n))} & new
    left |= {c for c in new if walls[c] == CRENEL}
    firm, found, props, stay = walls.keys() - left, set(), set(), set()
    was = net.put(dict.fromkeys(ring.line, CORNER))
    both = [*ring.home, *net.outside]  # inside and outside
    needed = set(flood(net.walk, both))

    def beside(c):
        return {c + off for off in STRAIGHT}

    def held(c):
        """Whether a wall comes up straight beside it before it does, or a gatehouse: the second wall comes last."""
        early = (
            n in firm and (c in ring.second or n in ring.line or n in props) for n in beside(c)
        )
        return any(early) or any(there.kind[n] in ways.GATES for n in beside(c))

    def free(c):
        """Whether a wall may stand there, too, and shuts her people off from nothing."""
        if net.what[c] != FREE or c in net.outside or c in doors:
            return False
        gone = net.put({c: CORNER})
        there = flood(net.walk, both)
        net.put(gone)
        return needed - there.keys() <= {c, *props}

    def onto(c, crenels):
        """The tiles from which one steps onto it: other crenels, or anything else outside."""
        near = [c + off for off in OFF if c in step(c + off)]
        return {
            n
            for n in near
            if (walls.get(n) == CRENEL if crenels else walls.get(n) != CRENEL and n not in inside)
        }

    left |= set().union(*(onto(c, False) for c in flood(lambda c: onto(c, True), late))) & new
    firm -= left
    while left:
        joins = {c for c in left if held(c)}
        found |= joins
        if not joins:
            room = sorted((n not in ring.within, n) for n in set().union(*map(beside, left)))
            prop = next((n for _, n in room if free(n)), None)
            if prop is None:
                stay |= (joins := {min(left)})
            else:
                props |= (joins := {prop})
                was.update(net.put({prop: CORNER}))
        firm |= joins
        left -= joins
    net.put(was)
    net.behind |= props & ring.within
    net.high |= net.behind
    return found, props, stay


def _weigh(ring, m, starts, lives):
    """What each tile of the line is worth: how far the nearest enemy walks to her when he crosses the ring there, on
    the land as it is without the ring. The gate has one such number for all of its outermost row."""
    walls, row, site = {c: which for c, (which, _) in ring.line.items()}, (), ()
    changed = ring.shut(m)
    bare = laid(m, shut=changed)
    if ring.gate:
        row, site = ring.gate.block((0,), ACROSS), ring.gate.takes().keys()
        for number in {m.number[c] for c in site} - {0}:
            changed.update(bare._take_off(number))
    for c, (which, top) in ring.line.items():
        if m.logic[c] & ways.WALL:
            bare.logic[c] &= ~(ways.WALL | CRENELLED | ways.MERLON)
            bare.height[c] = max(0, top - TALL[which])
            changed.add(c)
    for c in (*walls, *site):
        if m.logic[c] & ways.TREE:
            bare.logic[c] &= ~ways.TREE  # what grows there goes when it is built upon
            changed.add(c)
    for c in {c + off for c in changed for off in AROUND}:
        bare._relink(c)
    closed = laid(bare, walls | dict.fromkeys(row, WALL))
    found = _ways_in(bare, closed, {*walls, *row}, starts, lives)
    ring.worth = {c: found.get(c, MANY) for c in walls}
    if row:
        ring.worth[cell(ring.gate.front)] = min(found.get(c, MANY) for c in row)


def _reachable(ring, cores, band):
    """Leave land where moat and second wall would cut her people off, all her gates open: from something of hers, from
    the gate of the ring, or from the land outside."""
    m = opened(ring.built, ring.gate)
    must = cores | ({ring.gate.at(ring.gate.depth, 0)} if ring.gate else set())

    def steps(there):
        go = walk(there)
        return lambda c: () if c in ring.beyond else go(c)

    for _ in range(max(64, len(ring.strip) + len(ring.second) + 16)):
        moat = {c for c in ring.strip if digs(m, c)}
        done = laid(m, {c: which for c, (which, _) in ring.second.items()}, moat)
        after = flood(steps(done), [c for c in ring.home if done.link[c]]).keys()
        rest = (must - after) | (ring.beyond if ring.beyond.isdisjoint(after) else set())
        way = rest and (
            path(steps(m), after, rest, (moat | ring.second.keys()) & band)
            or path(steps(m), after, rest)
        )
        if not way:
            return
        ring.strip.difference_update(way)
        for c in {
            *way,
            *(a + off for a, b in zip(way, way[1:], strict=False) for off in PAST.get(b - a, ())),
        }:
            ring.second.pop(c, None)


def deposits(m, door, me):
    """The fields of stone and iron as far as the game lets her build walls, the nearest first: [("stone" or "iron",
    [tiles])]. `door` and `me` as `plan` takes them."""
    found, far = [], reach(m)
    door, centre = doorway(m, me) or (door, door)
    for name, bit in (("stone", STONE), ("iron", IRON)):
        left = {c for c in square(centre, 1, far) if m.logic[c] & bit}
        while left:
            field = flood(
                lambda c, left=left: [c + off for off in OFF if c + off in left], [min(left)]
            ).keys()
            left = left - field
            found.append((name, sorted(map(tile_of, field))))
    return sorted(found, key=lambda one: min(apart(tile, door) for tile in one[1]))
