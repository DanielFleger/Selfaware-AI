"""The map of ways her places share: when it is read from the game, and the roads of her slaves on it.

ways.py knows how the game walks; this module keeps one such map for all of her places in a match. The game stands still
while it writes the map: 0.4 seconds for the whole of it, 0.03 for a square of 100 tiles a side (belege/
2026-12-25_karte-der-wege, measured in play). So the whole map is read once, and the ground around each enemy keep once a
game month - what walls and moats stand there no other list tells. Houses come and go with the list of buildings, which
she has at every view."""

import importlib.util
import math
import os


def _beside(name):
    """A module that lies beside this file, loaded by its path as her starter loads this one."""
    path = os.path.join(os.path.dirname(os.path.abspath(__file__)), name + ".py")
    spec = importlib.util.spec_from_file_location("samurai_" + name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


ways = _beside("ways")
raid = _beside("raid")

SLAVE = 71  # source: ai/brain/situation.py, the unit table
MONTH = 800  # source: shc-lexicon popularity_rules.json, calendar - so many ticks has a game month
AROUND = 50  # source: own choice SAI 26.12.2026 - tiles to each side of an enemy keep that are read again every month
LAST = 399  # source: ai/hands/hands.py MAP_TILES - the last tile of a row
PACE = 10  # source: belege/2026-12-26_raubzug, plan_an_der_partie.py - ticks a slave needs for a tile: 1533 for 158


class Roads:
    """One map of ways for all her places. Before its first reading, and where the game gives no answer, a road is the
    straight line."""

    def __init__(self):
        self.map = None
        self.read_at = {}  # an enemy keep - None: the whole map - -> the tick it was last read
        self.table, self.tick = None, None  # the list of buildings and the tick it is of
        self.laid = None  # the tick of the list of buildings that is on the map

    def look(self, tick, buildings, keeps, ask):
        """At a view: the list of buildings, and what of the map is due. `keeps`: the tiles of her enemies' keeps;
        `ask(low, high)` asks the game for the map between two corners and returns what it wrote. What it raises goes on
        to the caller - and is not asked again before a month is over."""
        if self.tick is not None and tick < self.tick:
            self.__init__()  # a load, or another match
        self.table, self.tick = buildings, tick
        if self.map is None:
            if tick - self.read_at.get(None, tick - MONTH) >= MONTH:
                self.read_at[None] = tick
                text = ask((0, 0), (LAST, LAST))
                found = ways.Ways()
                found.read(text)
                self.map = found
            return
        old = [keep for keep in keeps if tick - self.read_at.get(keep, self.read_at[None]) >= MONTH]
        if old:
            keep = min(old, key=lambda keep: (self.read_at.get(keep, -1), keep))
            self.read_at[keep] = tick
            low = tuple(max(0, at - AROUND) for at in keep)
            high = tuple(min(LAST, at + AROUND) for at in keep)
            self.map.read(ask(low, high))
            self.laid = None

    def _lay(self):
        """The list of buildings she saw last on the map."""
        if self.laid != self.tick:
            self.map.build(self.table)
            self.laid = self.tick

    def stands(self, tile):
        """Whether somebody can stand on a tile. Before the map is there: yes."""
        if self.map is None:
            return True
        self._lay()
        return ways.on_map(tile) and bool(self.map.link[ways.cell(tile)])

    def around(self, start, goals, shut, team=()):
        """{goal: the tiles of the way there} from a tile to each of these tiles, on ways that touch none of the tiles `shut`.
        A goal no such way leads to is left out."""
        if self.map is None:
            found = {goal: line(start, goal) for goal in goals}
            return {goal: tiles for goal, tiles in found.items() if not {*tiles} & {*shut}}
        self._lay()
        near = next(iter(goals), start)
        begin = self.map.footing(tuple(start), near, SLAVE)
        feet = {goal: self.map.footing(goal, start, SLAVE) for goal in goals if ways.on_map(goal)}
        found = self.map.ways(SLAVE, begin, sorted({*feet.values()}), team=set(team), closed=shut)
        return {goal: found[foot].tiles for goal, foot in feet.items() if found[foot]}

    def to(self, start, houses, team=()):
        """{number: (tiles, the tick at which a slave is on each)} from a tile to these houses, {number: raid.House}. A
        house no way leads to is left out. `team`: the places whose gates open for her."""
        if self.map is None:
            return {number: straight(start, house) for number, house in houses.items()}
        self._lay()
        middle = (
            [sum(house.corner[axis] for house in houses.values()) / len(houses) for axis in (0, 1)]
            if houses
            else start
        )
        start = self.map.footing(start, middle, SLAVE)
        open_tiles = {
            number: sorted(
                (
                    tile
                    for tile in raid.ring(house)
                    if ways.on_map(tile) and self.map.link[ways.cell(tile)]
                ),
                key=lambda tile: (math.dist(tile, start), tile),
            )
            for number, house in houses.items()
        }
        found = {}
        # the nearest tile beside each house first; one that no way leads to may have others that can be reached
        for pick in (slice(0, 1), slice(1, None, 4)):
            asked = {
                number: tiles[pick]
                for number, tiles in open_tiles.items()
                if number not in found and tiles[pick]
            }
            goals = sorted({tile for tiles in asked.values() for tile in tiles})
            if not goals:
                break
            to = self.map.ways(SLAVE, start, goals, team=set(team))
            for number, tiles in asked.items():
                there = [to[tile] for tile in tiles if to[tile]]
                if there:
                    way = min(there, key=lambda way: way.ticks)
                    found[number] = (way.tiles, way.when)
        return found


def straight(start, house):
    """The straight line to the nearest tile beside a house, and when a slave would be on each tile of it."""
    tiles = line(start, min(raid.ring(house), key=lambda tile: (math.dist(tile, start), tile)))
    return tiles, [step * PACE for step in range(len(tiles))]


def line(start, goal):
    """The tiles of the straight line from one tile to another."""
    steps = raid.apart(start, goal)
    return [tuple(start)] + [
        tuple(round(a + (b - a) * step / steps) for a, b in zip(start, goal, strict=True))
        for step in range(1, steps + 1)
    ]
