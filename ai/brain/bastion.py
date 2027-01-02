"""SamurAI's towers: a defence turret with stairs of its own and her archers on it, inside the ring around her castle.

  where they stand   Bastions.site(map, inside, kept, spots, home): inside the ring, where the most of its moat comes under fire that no
                     tower of hers reaches yet. So the first one covers the longest piece, and when all of the moat is covered
                     she needs no more
                     Bastions.plan(...): all of them, as soon as the ring is planned, so that no house takes their ground meanwhile
  what comes next    Bastions.parts(map): the tower and the piece of wall first, the stairs once that wall stands
  who stands there   Bastions.posts(map): the tiles of every tower one can walk up to, CREW for each

The way up (source: Wissensregister S35, tried in the game in sonder13 to sonder21, src/selfaware/tools/experiments/auge_lauf_s.py): one
tile of high wall touches the middle of a side of the tower - its corners are closed -, and from that wall a flight of stairs leads
away, each tile 16 lower than the one before. A single tile of stairs falls too steeply, and nobody goes up. Who stands on a tower
stands on its inner tiles.

It decides nothing: when to build, and with whose gold, is the business of her starter (ai/run.py, bastions).
"""

import importlib.util
import os
from collections import namedtuple


def _load(name):
    path = os.path.join(os.path.dirname(os.path.abspath(__file__)), name + ".py")
    spec = importlib.util.spec_from_file_location("samurai_" + name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


ring = _load("ring")
ways, cell, tile_of, Part = ring.ways, ring.cell, ring.tile_of, ring.Part

KIND, MAPPER, SIDE, STONE = (
    76,
    112,
    5,
    15,
)  # source: shc-lexicon castle_parts.json - the defence turret: 5 tiles a side, 15 stone, 1,200
# health, 180 high
Shape = namedtuple("Shape", "mapper side stone")
SQUARE, ROUND = (
    77,
    78,
)  # source: OpenSHC, BuildingType.hpp - BT_TOWER4 and BT_TOWER5, the only ones that carry an engine
SHAPES = {  # source: VillageStudio/lib/gebaeude.json, and the stone as the game names it (KOSTEN, 01.01.2027)
    KIND: Shape(MAPPER, SIDE, STONE),
    SQUARE: Shape(113, 6, 35),  # source: see above
    ROUND: Shape(114, 6, 40),  # source: see above
}
ENGINEER = 30  # source: OpenSHC, UnitType.hpp - UT_E_ENGINEER
STAIRS = (
    27  # source: VillageStudio/lib/gebaeude.json, M_MAPPER_STAIR; tried in sonder13 to sonder21
)
FLIGHT = 5  # source: placeWalls 0x00502F30 - a high wall is 90 high, and after five steps of 16 the next one is the ground
STAIR_STONE = 0.5  # source: taken over from the high wall (ring.PRICE), not measured for stairs
CREW = (SIDE - 2) ** 2  # one archer on each inner tile
REFUSED = 4  # source: ai/brain/mason.py - so many looks in a row is a part ordered and missing still before she gives the place up
NEAR = 3  # source: own choice SAI 01.01.2027, not measured - Daniel's to decide
TAKEN = ring.NO_MOAT | ways.STAIRS | ring.PLANNED  # what lies where no part of it may stand


class Bastion(namedtuple("Bastion", "corner side kind", defaults=(KIND,))):
    """`corner`: the north-west corner of its tower; `side`: on which side of it the wall and the stairs lie (0 north, 2 east, 4 south,
    6 west, as in ring.ENTRY); `kind`: which tower it is (SHAPES). One of six tiles a side has no tile in its middle: there the wall
    lies at the third one, tried with both large towers on 01.01.2027."""

    __slots__ = ()

    def _out(self, tiles):
        """The tile so many tiles away from the middle of the tower, on the side of its stairs."""
        (x, y), middle = self.corner, SIDE // 2
        if tiles > middle and self.side in (2, 4):
            tiles += (
                SHAPES[self.kind].side - SIDE
            )  # the larger ones reach farther to the east and to the south
        dx, dy = {0: (0, -1), 2: (1, 0), 4: (0, 1), 6: (-1, 0)}[self.side]
        return x + middle + dx * tiles, y + middle + dy * tiles

    @property
    def middle(self):
        return self._out(0)

    @property
    def wall(self):
        return self._out(SIDE // 2 + 1)

    @property
    def steps(self):
        """The tiles of the stairs, the highest first."""
        return [self._out(SIDE // 2 + 2 + n) for n in range(FLIGHT)]

    @property
    def foot(self):
        """Where one comes onto the stairs."""
        return self._out(SIDE // 2 + 2 + FLIGHT)

    def tower(self):
        return ring.square(self.corner, SHAPES[self.kind].side)

    def cells(self):
        """All the ground it takes, the foot of the stairs, too."""
        return self.tower() | {cell(tile) for tile in (self.wall, *self.steps, self.foot)}

    def posts(self):
        """The inner tiles of the tower, its middle first."""
        x, y = self.corner
        within = range(1, SHAPES[self.kind].side - 1)
        inner = [(x + i, y + j) for j in within for i in within]
        return sorted(inner, key=lambda tile: (ways.apart(tile, self.middle), tile))

    def parts(self, m):
        """What of it does not stand yet: [ring.Part]. The stairs come last: they are reckoned from the wall they begin at."""
        found, wall = [], cell(self.wall)
        shape = SHAPES[self.kind]
        if m.kind[cell(self.middle)] != self.kind:
            found.append(
                Part("tower", shape.mapper, 0, self.corner, self.corner, 1, shape.stone, 0, None)
            )
        if not m.logic[wall] & ways.WALL:
            stone = ring.PRICE[ring.HIGH_WALL]
            found.append(Part("wall", ring.HIGH_WALL, 0, self.wall, self.wall, 1, stone, 0, None))
        elif not all(m.logic[cell(tile)] & ways.STAIRS for tile in self.steps):
            first, last = self.steps[0], self.steps[-1]
            found.append(
                Part("wall", STAIRS, 0, first, last, FLIGHT, FLIGHT * STAIR_STONE, 0, None)
            )
        return found

    def open(self, m):
        """Whether one can walk up to its top, by the map."""
        foot = cell(self.foot)
        return cell(self.middle) in ring.flood(ring.walk(m), [foot], most=len(self.cells()))

    def stone(self):
        """The stone all of it takes."""
        return SHAPES[self.kind].stone + ring.PRICE[ring.HIGH_WALL] + FLIGHT * STAIR_STONE


def ground(part):
    """The tiles an order of hers takes: the square of a tower, the tiles of a drag in a straight line."""
    (x, y), (to_x, to_y) = part.start, part.end
    if part.kind == "tower":
        side = range(next(shape.side for shape in SHAPES.values() if shape.mapper == part.mapper))
        return {(x + i, y + j) for i in side for j in side}
    return {
        (a, b)
        for a in range(min(x, to_x), max(x, to_x) + 1)
        for b in range(min(y, to_y), max(y, to_y) + 1)
    }


def front(m, inside, strip):
    """The cells of the moat around `inside`, the cells in her ring: those of her plan (`strip`), and what is dug by the map - after a
    restart her plan names only the piece beside the gate. A moat with nothing but her own land around it, that of her granary, is none
    of it."""
    found, seen = set(strip), set()
    for start in ring.around(inside, 1):
        if start in seen or not m.logic[start] & ways.MOAT:
            continue
        piece, todo, outer = {start}, [start], False
        while todo:
            for c in ring.around([todo.pop()], 1):
                if m.logic[c] & ways.MOAT:
                    if c not in piece:
                        piece.add(c)
                        todo.append(c)
                elif m.link[c] and c not in inside:
                    outer = True
        seen |= piece
        if outer:
            found |= piece
    return found


def standing(m, me, tower=KIND):
    """Her towers of this kind (SHAPES), from the map: each with the side its stairs are on; those without any are left out."""
    found = []
    for number, (kind, cells) in m.stands.items():
        if kind != tower or m.owner.get(number) != me or not cells:
            continue
        for side in (0, 2, 4, 6):
            one = Bastion(tile_of(cells[0]), side, tower)
            if m.logic[cell(one.wall)] & ways.WALL and m.logic[cell(one.steps[0])] & ways.STAIRS:
                found.append(one)
                break
    return sorted(found)


def closes(m, one, land):
    """Whether it would close a lane: whether from one of the open tiles around it people get to another one only through the ground it
    takes. They may go NEAR tiles around it, no farther: a way through half of her town is no way around."""
    solid = one.cells() - {cell(one.foot)}
    edge = {c for c in ring.around(solid, 1) if c in land} - solid
    near = ring.around(solid, NEAR)
    steps = ring.walk(m)
    reached = ring.flood(lambda c: [n for n in steps(c) if n in near], [cell(one.foot)], shut=solid)
    return not edge <= reached.keys()


class Bastions:
    """The towers of one place. `all`: those that stand and the one she is at; `reach`: how far off her archers keep somebody under
    fire."""

    def __init__(self, me, reach):
        self.me, self.reach = me, reach
        self.all = []
        self.next = []  # the places kept for the others (plan)
        self.done = set()  # the corners of those that stood whole when she last looked
        self.bad = {}  # corner -> the kinds of its parts that did not come about there, of the places she has given up
        self.ordered = {}  # (mapper, start) -> how many looks in a row it was ordered and is missing still

    def look(self, m):
        """Takes over what stands, also from before her starter was closed."""
        self.all += [
            one for one in standing(m, self.me) if one.corner not in {b.corner for b in self.all}
        ]

    def parts(self, m, one):
        """What of this tower is due now: [Part]. A place the game has refused REFUSED times is given up."""
        due = one.parts(m)
        keys = {(part.mapper, part.start) for part in due}
        hers = {*one.steps, one.wall, one.corner}
        self.ordered = {
            key: n for key, n in self.ordered.items() if key in keys or key[1] not in hers
        }
        never = [key for key in keys if self.ordered.get(key, 0) >= REFUSED]
        if never:
            self.bad[one.corner] = sorted(mapper for mapper, _start in never)
            self.done.discard(one.corner)
            self.all.remove(one)
            return []
        (self.done.discard if due else self.done.add)(one.corner)
        return due

    def sent(self, parts):
        """These have been ordered, or wait for the moment at which nobody stands on their ground."""
        for part in parts:
            key = part.mapper, part.start
            self.ordered[key] = self.ordered.get(key, 0) + 1

    def takes(self, corner, side):
        """Whether a house with so many tiles a side would stand on the ground of one of her towers, or at the foot of its stairs."""
        house = ring.square(corner, side)
        return any(not house.isdisjoint(one.cells()) for one in self.all + self.next)

    def plan(self, m, inside, kept, spots, home):
        """Where the towers go that are missing yet, the first one first: site() again and again, until all of `spots` is under fire or
        there is no more room. What the arguments are: site()."""
        self.next, kept = [], set(kept)
        kept.update(tile_of(c) for one in self.all for c in one.cells())
        while (one := self.site(m, inside, kept, spots, home)) is not None:
            self.next.append(one)
            kept.update(tile_of(c) for c in one.cells())

    def rising(self):
        """The cells of those that do not stand whole yet, where nobody of hers is to stand."""
        return {c for one in self.all if one.corner not in self.done for c in one.cells()}

    def bare(self, spots):
        """Those of these tiles that none of her towers reaches, those that have only their place yet counted in."""
        tops = [one.middle for one in self.all + self.next]
        return [spot for spot in spots if all(ways.apart(spot, top) > self.reach for top in tops)]

    def site(self, m, inside, kept, spots, home):
        """The Bastion from which the most of `spots` come under fire that no tower of hers reaches yet, None when there is none. Of
        equal ones the one nearer to them stands. `inside`: the cells it may stand on, `kept`: tiles that are for something else,
        `home`: cells from where her archers come. All around it one can still walk: it closes no lane."""
        bare = self.bare(spots)
        if not bare:
            return None
        land = ring.flood(ring.walk(m), [c for c in home if m.link[c]])
        kept = {cell(tile) for tile in kept if ways.on_map(tile)}
        free = {
            c for c in inside if c in land and not m.logic[c] & TAKEN and not m.number[c]
        } - kept
        offers = []
        for c in free:
            corner = tile_of(c)
            if corner in self.bad or cell((corner[0] + SIDE - 1, corner[1] + SIDE - 1)) not in free:
                continue
            if not ring.square(corner, SIDE) <= free:
                continue
            middle = Bastion(corner, 0).middle
            near = [n for n in (ways.apart(spot, middle) for spot in bare) if n <= self.reach]
            if near:
                offers.append((-len(near), sum(near), corner))
        for _covered, _far, corner in sorted(offers):
            side = self.side(m, corner, free, land)
            if side is not None:
                return Bastion(corner, side)
        return None

    @staticmethod
    def side(m, corner, free, land, kind=KIND):
        """The side its stairs can lie on so that the way to them is shortest, None when it has no room with any."""
        ways_up = []
        for side in (0, 2, 4, 6):
            one = Bastion(corner, side, kind)
            cells = one.cells()
            if (
                cells <= free
                and len({m.height[c] for c in cells}) == 1
                and not closes(m, one, land)
            ):
                ways_up.append((land[cell(one.foot)], side))
        return min(ways_up)[1] if ways_up else None

    def posts(self, m):
        """[tile] of all the places for an archer on those of her towers one can walk up to: first one on each of them, then the second
        on each, and so on."""
        ready = [one.posts() for one in self.all if not one.parts(m) and one.open(m)]
        return [tile for rank in zip(*ready, strict=True) for tile in rank]
