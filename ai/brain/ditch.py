"""The moat around her granary: a row of water on each of its four sides, right outside of the wall there (castle.py).

It costs her no gold but what a few slaves cost, and they go on to raid when it is dug (Daniel, 27.12.2026). Wall, water and pits together leave
one way to her granary, over a pit:

  an assassin   gets onto a wall only from the tile straight before it, however low it is (ring.py, climbs: read in the game's code).
                These tiles are water now, but for those at the corners - and there the pits lie.
  a slave       sets on fire what he stands beside. Beside the granary there are the tiles of the wall and the four corners, and
                a house of hers that burns next to it there is none: nothing is built on this ground (castle.reserved).

At each corner three tiles stay land. Her farmers come and go there, and her pits take none of hers.

Who marks what and who digs where goes as at the ring around her castle (mason.py, ring.py), and like there the map tells what stands."""

import importlib.util
import os
import sys


def _beside(name):
    """A module that lies beside this file, loaded once and shared via sys.modules."""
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


mason = _beside("mason")
ring = mason.ring
AWAY = 2  # source: castle.py, sides - the wall stands one tile off the granary, the water right outside of it
CREW = 6  # source: ai/brain/raid.py SQUAD - the six slaves of the start. With 4 the other two stood at the post until they had dug
# (Daniel saw it three times on 29.12.2026)


def rows(granary, size):
    """The tiles of the water, the four sides one after the other: above, below, left and right of the granary whose corner tile
    this is. None of them is as long as the square around it: the corners stay open."""
    x, y = granary
    along = range(size)
    return [
        [(x + n, y - AWAY) for n in along],
        [(x + n, y + size - 1 + AWAY) for n in along],
        [(x - AWAY, y + n) for n in along],
        [(x + size - 1 + AWAY, y + n) for n in along],
    ]


class Ditch:
    """The moat around one granary. `door`: a tile before the door of her keep; from there her people come."""

    def __init__(self, granary, size, door):
        self.granary = granary
        self.box = [
            (at - AWAY - 1, at + size + AWAY) for at in granary
        ]  # what of the map to look at
        water = ring.Ring()
        water.strip = {ring.cell(tile) for row in rows(granary, size) for tile in row}
        water.first, water.edge, water.gate = set(water.strip), (), None
        water.home = sorted(ring.square(door, 1, 1))
        self.tiles = len(water.strip)
        self.works = mason.Mason()  # its strokes and its diggers go as at the ring
        self.works.ring = water
        self.men = 0  # how many are to dig now
        self.looked = None  # the tick at which she looked at it last
        self.closed = False  # whether all of it was dug then

    def left(self, m):
        """How many tiles are not dug yet. What a house or a tree stands on is none of them: the game takes no water there."""
        return sum(ring.digs(m, cell) for cell in self.works.ring.strip)

    def crew(self, m, raid):
        """How many are worth sending: as many as the next raid takes, for that is what they do afterwards, and no more than find room."""
        left = self.left(m)
        self.men = min(raid or CREW, ring.CROWD * left)
        return self.men

    def strokes(self, m):
        """The strokes of the moat brush that are due: [(tile, 0 to mark or 1 to take back)]."""
        return self.works.strokes(m, self.men)

    def spades(self, m, idle, busy):
        """{a marked tile: [who goes to dig there]} for those who stand about."""
        return self.works.spades(m, idle, busy)
