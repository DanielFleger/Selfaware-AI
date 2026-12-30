"""SamurAI's break-through: where her slaves fill in an enemy's moat, so that her assassins get to his lord.

What keeps assassins out of a castle is water, hardly ever a wall: they climb walls, but nobody climbs out of a moat. Of the
128 castles the computer lords have in the game, built to the end on level ground, assassins get into 5 on foot and into 108
over the walls. Of the other 20 slaves open 16 when they fill a lane of moat: all of Nizar's, seven of eight of Frederick's
and one of Saladin's (belege/2026-12-27_klettern/ergebnisse/k25_graeben_der_burgen.txt; reckoned, not tried in a match).
Wolf's 4, 6 and 7 stay shut, because a wall stands before the water there and slaves climb none, and Emir's 5 behind crenels.

  breach = Breach(road, start, goals, keeps, team, falls)   the land, looked at once
  breach.lane(men)    the Lane so many slaves open, or None: there is a way already, no lane leads in, or they all fall
                      first. Send twice the fewest it takes: with arrows that hit by chance those fewest came through in 72
                      to 94 of 100 runs at the two closed castles of the saved games, half as many again in 85 to 100, twice
                      as many in 98 to 100 (k28_verluste.txt there; without those who fall on the way to the bank)
  breach.through(breach.reached(road))    whether the lane is through on the map as it has been read since

The order is the game's own, "fill the moat here", with the tile Stage.order. What it does with it is replayed here as it stands
in its code: the group walks to the bank that is nearest to that tile over water (Breach._bank); there each man takes the tile
of the moat that costs him least (Crew.fill), so that they spread along the bank and work towards the tile of the order; four
strokes and the tile is land. Then he takes the next one, until none of the moat is left. Behind a second moat lies a second
order: the game drops one for water to whose bank they do not get yet.

It decides nothing: whether to open a castle is aims.py's business, sappers.py leads the slaves. When the lane is through, the
next reading of the map shows it, and her usual storm finds its way. Nizar shuts his castles within the first tenth to quarter
of his building steps, Frederick not before two thirds of them (k29_wann_dicht.txt there).

NOT in here: that his men come out, that he digs the moat anew, fires, and what the way to the bank costs - that tells
raid.Fear."""

import importlib.util
import math
import operator
import pathlib
import sys
from bisect import insort
from collections import Counter, namedtuple
from heapq import heappop, heappush


def _beside(name):
    """The file of this name in the same folder: the game's bridge starts these files alone, not as a package."""
    key = "samurai_" + name
    module = sys.modules.get(key)
    if module is not None:
        return module
    path = pathlib.Path(__file__).resolve().with_name(name + ".py")
    spec = importlib.util.spec_from_file_location(key, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[key] = module
    try:
        spec.loader.exec_module(module)
    except BaseException:
        sys.modules.pop(key, None)
        raise
    return module


def _load_native():
    key = "samurai__native"
    module = sys.modules.get(key)
    if module is not None:
        return module
    path = pathlib.Path(__file__).resolve().parents[1] / "_native.py"
    if not path.is_file():
        return None
    spec = importlib.util.spec_from_file_location(key, path)
    if spec is None or spec.loader is None:
        return None
    module = importlib.util.module_from_spec(spec)
    sys.modules[key] = module
    try:
        spec.loader.exec_module(module)
    except BaseException:
        sys.modules.pop(key, None)
        return None
    return module


_native = _load_native()
cover = _beside("cover")
ways = cover.ways
_MOAT_TRANS = bytes(1 if b & 0x40 else 0 for b in range(256))

STROKES, STROKE = 4, 48  # source: removeMoat 0x005113F0 and the pictures of a slave who digs (UpdateSlave 0x00571C00): so many
# strokes make a tile of moat land again, and so many ticks each of them takes
PACE = 12  # source: ai/brain/raid.py SLAVE_PACE - ticks a slave needs for a tile
CROWD, FULL = 20, 100  # source: findNearestFriendlyMoatTileForDigging 0x005111D0 - for each man who works at a tile it counts for
# so much farther off, and from this on nobody more goes there
PRICE = 0.3  # source: ai/brain/raid.py PRICE - how many slaves 1,000 ticks are worth
NEAR = 3  # source: own choice WEG 27.12.2026 - nobody keeps lines of fire for water: there counts the worst of the land so near
SURE = 1.28  # source: normal distribution - in nine of ten cases no more are hit than expected and so many times its root
SPREAD = 0.618  # source: golden ratio - its multiples spread evenly over a row, however many there are

Lane = namedtuple("Lane", "stages ticks lost tiles")
Lane.__doc__ = """What slaves do who open a castle: `stages` one order after the other, one for each moat, `ticks` from when they
come to the first bank until the way is open, `lost` how many of them have fallen until then, `tiles` what is land by then."""
Stage = namedtuple("Stage", "order bank ticks")
Stage.__doc__ = """`order`: the tile of the moat for the order; `bank`: the tile where it leads them to the water; `ticks`: from
when they come to the first bank until this moat is crossed, and the next order is due."""


class Breach:
    """The ground between a tile `start`, from where slaves and assassins come, and the `goals`, the tiles beside his lord.
    `keeps` {place: tile} and `team`, the places on her side: of the moats those count as hers that lie nearer to a keep
    of her side than to any other - the map does not tell whose a moat is, and the game lets nobody fill his own. The
    gates of all others are shut. `falls`: for each cell how many of a squad fall there in 1,000 ticks (cover.Plain)."""

    def __init__(self, road, start, goals, keeps, team, falls=None, price=PRICE):
        self.map, self.falls, self.hot = road, falls, {}
        self.gates = road.gates(team)  # and the drawbridges
        if sys.byteorder == "little" and ways.MOAT == 0x40000000:
            moat_bytes = bytes(memoryview(road.logic).cast("B")[3::4]).translate(_MOAT_TRANS)
            wet_cells, find = [], moat_bytes.find
            pos = find(1)
            while pos != -1:
                if pos not in self.gates:
                    wet_cells.append(pos)
                pos = find(1, pos + 1)
        else:
            wet_cells = [
                cell
                for cell, what in enumerate(road.logic)
                if what & ways.MOAT and cell not in self.gates
            ]
        self.wet = {cell for cell in wet_cells if self._foreign(ways.tile_of(cell), keeps, team)}
        dry = road.filled(self.wet)
        self.link, self.over, self.height = dry.link, dry.steep(), dry.height
        for cell in self.wet:  # to fill a tile one stands beside it, and not too high above
            for d, off in enumerate(ways.OFF):
                if road.height[cell + off] > road.height[cell] + ways.CLIFF:
                    self.link[cell + off] &= ~(1 << (d + 4) % 8)
        self.start = ways.cell(road.footing(tuple(start), tuple(start)))
        self.inside = self._inside({ways.cell(goal) for goal in goals})
        self.doors = {cell for cell in self.wet if self._opens(cell)}
        self.moats = [] if self.start in self.inside else self._cheapest(price)
        self.ground = bytearray(b"\1") * ways.CELLS  # 0: nobody goes there, 1: land, 2: land to which slaves get
        for cell in self.wet | self.gates:
            self.ground[cell] = 0
        if self.moats:
            self._reach(self.ground, self.start)

    @staticmethod
    def _foreign(tile, keeps, team):
        return min(keeps, key=lambda place: ways.apart(tile, keeps[place])) not in team

    def _inside(self, goals):
        """The cells from which assassins get to the goals as things are, over walls, but not over water."""
        shut = self.wet | self.gates
        found, line = set(goals), [*goals]
        for cell in line:
            for d, off in enumerate(ways.OFF):
                other = cell + off
                if other not in found and other not in shut and self.over[other] >> (d + 4) % 8 & 1:
                    found.add(other)
                    line.append(other)
        return found

    def _opens(self, cell):
        """Whether assassins get in from this tile of the moat once it is land."""
        return any(self.over[cell] >> d & 1 and cell + off in self.inside for d, off in enumerate(ways.OFF))

    def _cheapest(self, price):
        """The way that costs slaves least: [(the tiles of a moat on it, the land behind them)] for one moat after the other;
        behind the last one (None) the assassins go on alone. Empty when no way leads in."""
        if not self.doors:
            return []
        if _native is not None and _native.enabled():
            handled, cell_path = _native.breach_cheapest(
                self.link, self.falls, self.start, self.wet, self.gates, self.doors, price
            )
            if handled:
                moats, water = [], []
                for cell in [*cell_path, None] if cell_path else ():
                    if cell in self.wet:
                        water.append(cell)
                    elif water:
                        moats.append((water, cell))
                        water = []
                return moats
        doors = [ways.tile_of(cell) for cell in self.doors]

        def step(cell):
            ticks = PACE + (STROKES * STROKE if cell in self.wet else 0)
            return ticks * (price + self.fire(cell))

        shut = cover.barred(bytearray(ways.CELLS), self.gates)
        if not shut[self.start]:
            if self.falls is None:
                free = bytearray(b"\x01") * ways.CELLS
            else:
                free = bytearray(map(operator.not_, self.falls))
            for cell in self.wet:
                free[cell] = 0
            for cell in self.gates:
                free[cell] = 0
            begun = cover.flood(
                self.link, self.start, free, PACE * price, step, goals=[doors], shut=shut
            )
            tree = cover.grow(self.link, {}, step, [doors], shut=shut, begun=begun)
        else:
            tree = cover.grow(self.link, {self.start: 0.0}, step, [doors], shut=shut)
        met = [(tree.cost(door), door) for door in doors if tree.cost(door) is not None]
        moats, water = [], []
        for cell in [*map(ways.cell, tree.way(min(met)[1])), None] if met else ():
            if cell in self.wet:
                water.append(cell)
            elif water:
                moats.append((water, cell))
                water = []
        return moats

    def fire(self, cell):
        """How many of a squad fall in 1,000 ticks on this cell."""
        if self.falls is None:
            return 0.0
        if cell not in self.wet:
            return self.falls[cell]
        if cell not in self.hot:
            around = range(-NEAR, NEAR + 1)
            self.hot[cell] = max(self.falls[cell + x + y * ways.WIDE] for x in around for y in around)
        return self.hot[cell]

    def _reach(self, ground, start):
        """Mark all the land to which slaves get from here, and return it."""
        ground[start], line = 2, [start]
        for cell in line:
            for off in ways.CLOCKWISE[self.link[cell]]:
                if ground[cell + off] == 1:
                    ground[cell + off] = 2
                    line.append(cell + off)
        return line

    @property
    def open(self):
        """Whether assassins get in as things are: then slaves have nothing to do here."""
        return self.start in self.inside

    def reached(self, road):
        """The ground (as `ground`) to which slaves get by now: `road` is the map read anew since, on which the tiles they have
        filled in are land."""
        ground = self.ground[:]
        left = [cell for cell in self.wet if not road.logic[cell] & ways.MOAT]
        for cell in left:
            ground[cell] = 1
        for cell in left:
            beside = (ground[cell + off] for off in ways.CLOCKWISE[self.link[cell]])
            if ground[cell] == 1 and 2 in beside:
                self._reach(ground, cell)
        return ground

    def through(self, ground):
        """Whether assassins get in over what slaves reach by now (reached)."""
        return any(ground[cell] == 2 for cell in self.doors)

    def lane(self, men):
        """The Lane so many slaves open, by those orders that lead over each moat first; None when they open none."""
        crew, stages = None, []
        for water, behind in self.moats:
            best = None
            for order in water:
                ground = crew.ground if crew else self.ground
                bank = self._bank(ground, order)
                if bank is not None:
                    new = Crew(self, men, bank) if crew is None else crew.sent(bank)
                    if new.fill(order, behind, best.tick if best else math.inf):
                        best, stage = new, Stage(ways.tile_of(order), ways.tile_of(bank), new.tick)
            if best is None:
                return None
            crew = best
            stages.append(stage)
        return Lane(stages, crew.tick, crew.lost, crew.land) if crew else None

    def _bank(self, ground, order):
        """Where a group walks that is told to fill this tile: the first land, going out from it over the water, to which they
        get on foot. source: canNavigateFunctionReturnsArea 0x004A6DF0"""
        seen, line = {order}, [order]
        for cell in line:
            for off in ways.OFF:
                if ground[cell + off] == 2:
                    return cell + off
                if cell + off not in seen and self.map.logic[cell + off] & ways.MOAT and ground[cell + off] != 2:
                    seen.add(cell + off)
                    line.append(cell + off)
        return None


class Crew:
    """Slaves at a moat, man by man, as the game leads them. source: UpdateSlave 0x00571C00, state US_DIG"""

    def __init__(self, breach, men, bank):
        self.breach, self.ground = breach, breach.ground[:]
        self.at = dict(enumerate(self._places(bank, men)))  # man -> where he stands
        self.left = {}  # tile -> how many strokes it still takes, where one has begun
        self.tick, self.hurt, self.lost, self.land = 0, 0.0, 0, []

    def sent(self, bank):
        """The same men with the next order, when they have come to its bank."""
        new = Crew.__new__(Crew)
        new.breach, new.ground, new.left, new.land = self.breach, self.ground[:], {**self.left}, [*self.land]
        new.hurt, new.lost = self.hurt, self.lost
        new.tick = self.tick + PACE * self._steps(bank)
        new.at = dict(zip(self.at, new._places(bank, len(self.at)), strict=False))
        return new

    def _places(self, bank, men):
        """The tiles where so many stand who were sent to this one: it and those next to it, and where there are too few of them
        several on one."""
        found, seen = [bank], {bank}
        for cell in found:
            for off in ways.CLOCKWISE[self.breach.link[cell]]:
                if self.ground[cell + off] == 2 and cell + off not in seen:
                    seen.add(cell + off)
                    found.append(cell + off)
            if len(found) >= men:
                break
        return [found[man % len(found)] for man in range(men)]

    def _steps(self, bank):
        """How many steps it is from the first of the men to this tile."""
        front, seen, men, steps = [bank], {bank}, set(self.at.values()), 0
        while front and not men & seen:
            sides = {cell + off for cell in front for off in ways.CLOCKWISE[self.breach.link[cell]]}
            front = [cell for cell in sides - seen if self.ground[cell] == 2]
            seen.update(front)
            steps += 1
        return steps

    def _stand(self, cell, high):
        """The tile where a man stands who fills this one. source: setXYBasedOnMoatID 0x005003D0,
        findTileInSameAreaAndNoTooHeightDifference 0x00500370"""
        sides, height = (cell + off for off in ways.OFF), self.breach.height
        return next((side for side in sides if self.ground[side] == 2 and height[side] <= high + ways.CLIFF), None)

    def _bears(self, tick):
        """They stand in the fire until this tick: who falls. First the one in front, then by turns one of those behind and one
        of those in front: his shooters share them out among themselves.
        source: 0x0054B0D0 - whom another aims at already counts for them as six tiles farther off"""
        self.hurt += (tick - self.tick) / 1000 * max(map(self.breach.fire, self.at.values()))
        self.tick, fallen = tick, []
        while self.at and self.hurt + SURE * math.sqrt(self.hurt) >= self.lost + 1:
            man = sorted(self.at)[int(self.lost * SPREAD % 1 * len(self.at))]
            del self.at[man]
            fallen.append(man)
            self.lost += 1
        return fallen

    def fill(self, order, behind, most):
        """They fill the moat with the order for this tile until slaves get to the land `behind` it, or assassins get in from it
        (None): whether they come to that, and before `most` ticks. Each man takes the tile that is nearest to him and to
        that of the order (this counts half) and where few work already, stands beside it and shovels.
        source: findNearestFriendlyMoatTileForDigging 0x005111D0"""
        breach, high = self.breach, self.breach.map.height
        self.to = ways.tile_of(order)
        works, crowd = {}, Counter()  # man -> his tile, tile -> how many work there
        due = dict.fromkeys(self.at, self.tick)  # man -> the tick of his next stroke, or when he looks for a tile
        line = [(self.tick, man) for man in self.at]
        edge = []  # the tiles beside which somebody can stand, those first that are nearest to that of the order

        def reached(cells):
            for cell in cells:
                if self.ground[cell] != 2 and self._stand(cell, high[cell]) is not None:
                    x, y = ways.tile_of(cell)
                    insort(edge, ((abs(x - self.to[0]) + abs(y - self.to[1])) // 2, cell, x, y))

        def looks(here):
            """The tile a man takes who stands here, None when there is none left for him."""
            (from_x, from_y), best = ways.tile_of(here), (math.inf, None)
            for near, cell, x, y in edge:
                if near > best[0]:
                    break
                if CROWD * crowd[cell] < FULL:
                    far = near + max(abs(x - from_x), abs(y - from_y)) + CROWD * crowd[cell]
                    best = min(best, (far, cell))
            return best[1]

        reached(breach.wet)
        while line:
            tick, man = heappop(line)
            if due.get(man) != tick:
                continue  # he has fallen, or somebody else has filled his tile
            if tick >= most:
                return False
            for fallen in self._bears(tick):
                crowd[works.pop(fallen, None)] -= 1
                del due[fallen]
            if not self.at:
                return False
            if man not in self.at:
                continue
            cell = works.get(man)
            if cell is not None and self.ground[cell] != 2:
                self.left[cell] = self.left.get(cell, STROKES) - 1
                if self.left[cell]:
                    due[man] = tick + STROKE
                    heappush(line, (due[man], man))
                    continue
                self.land.append(ways.tile_of(cell))
                new = breach._reach(self.ground, cell)
                if cell in breach.doors if behind is None else self.ground[behind] == 2:
                    return True
                known = {place for _, place, _, _ in edge}
                edge = [one for one in edge if one[1] != cell]
                reached({place + off for place in new for off in ways.OFF} & breach.wet - known)
                for mate in [mate for mate, tile in works.items() if tile == cell and mate != man]:
                    due[mate] = tick
                    heappush(line, (tick, mate))
            crowd[works.pop(man, None)] -= 1
            cell = looks(self.at[man])
            stand = None if cell is None else self._stand(cell, breach.height[self.at[man]])
            if stand is not None:
                crowd[cell] += 1
                walks = PACE * ways.apart(ways.tile_of(self.at[man]), ways.tile_of(stand))
                works[man], self.at[man], due[man] = cell, stand, tick + walks + STROKE
                heappush(line, (due[man], man))
        return False
