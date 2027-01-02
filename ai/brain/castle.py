"""SamurAI's castle: what she builds to keep what she has.

Daniel 24.12.2026, 23:42: "Burgen, bzw. mauern torhäuser treppen burggraben etc." What stands here is what was tried
in vanilla in the night of 25.12.2026 (team probes 19 and 20, on the place nobody played) and what Daniel had settled
before:

  the granary ring   a wall on each of the four sides of her granary, the corners left open, and a killing pit at each
                     corner (Daniel 18.10.2026: "machs doch einfach wie Nomade und bau den Kornspeicher ein bis auf
                     die Ecken"; of the pits: "4 Holz ist ja wohl sehr wenig, wenn es einem Assassinen das Leben
                     nimmt"). Her farmers come and go by the corners; whoever comes for her food has to step on a
                     corner too. The pit takes an enemy who steps on it and never one of hers (read from the game's
                     code on the PC, src/selfaware/macro/kornring.py; not seen in vanilla).

Measured in vanilla: a lookout tower stands for 10 stone, but a shooter sent onto it stopped on the ground beside it, and so did
one sent onto a wall - a single tile of stairs is too steep; with five of them that lead away from the wall one gets up
(Wissensregister S35), and so her towers are built (bastion.py); a small gatehouse stood at (67, 196) from tick 370 on (team probe 20, in every list of
buildings after it); a moat can be planned (game command 21) and is dug by a unit sent to it (two tiles in 1200 ticks by
one archer); a unit sent to a tile of the keep stands on the keep. Wall, moat and gate around all of her land: ring.py.

This file knows the tiles and what they cost. Her starter (run.py, fortify) sends the drags and reads from the game
what stands.
"""

import math

QUARTERS_A_TILE = 2  # source: measured 25.12.2026 in vanilla (team probe 20): a drag of 8 tiles of high wall took 4
# stone, one of 4 tiles of low wall 1 stone; read on the PC from the game's code as quarters of a stone a tile
PIT_WOOD = 6  # source: measured 25.12.2026 in vanilla (team probe 19): a killing pit took 6 wood
AROUND = 2  # source: reserved() below - so many tiles on every side of her granary are for its wall, its pits and its moat
PIT = "BT_KILLINGPIT"  # VillageStudio/lib/gebaeude.json, "laufzeitName"


def sides(granary, size):
    """The four sides of the ring around a granary with its corner tile at `granary`: (first tile, last tile) of each
    drag - above, below, left and right of it. The four corner tiles belong to none of them."""
    x, y = granary
    return [
        ((x, y - 1), (x + size - 1, y - 1)),
        ((x, y + size), (x + size - 1, y + size)),
        ((x - 1, y), (x - 1, y + size - 1)),
        ((x + size, y), (x + size, y + size - 1)),
    ]


def tiles(side):
    """Every tile of a straight drag."""
    (x0, y0), (x1, y1) = side
    return [(x, y) for x in range(x0, x1 + 1) for y in range(y0, y1 + 1)]


def corners(granary, size):
    """The four tiles that stay open: her farmers' way in, and where the pits lie."""
    x, y = granary
    return [(x - 1, y - 1), (x + size, y - 1), (x - 1, y + size), (x + size, y + size)]


def stone(length):
    """The stone a drag of so many tiles of high wall takes."""
    return math.ceil(length * QUARTERS_A_TILE / 4)


def open_sides(granary, size, standing):
    """The sides of the ring that are not whole yet. `standing`: the tiles that carry a wall."""
    return [side for side in sides(granary, size) if any(t not in standing for t in tiles(side))]


def reserved(place, length, granary, size):
    """Whether a building of `length` tiles a side whose first tile is `place` would stand on a tile her granary's
    wall, one of its pits or its moat takes (or on the granary itself): the square two tiles wider than the granary on
    every side. Team probes 31 and 32 (25.12.2026): once her books named an apple farm as her first workplace, it was built
    right beside the new granary, on the tiles of the wall's fourth side - that side never came (30 tries a probe),
    and with it no pits."""
    low = (granary[0] - AROUND, granary[1] - AROUND)
    high = (granary[0] + size + AROUND - 1, granary[1] + size + AROUND - 1)
    return all(
        place[axis] <= high[axis] and place[axis] + length - 1 >= low[axis] for axis in (0, 1)
    )
