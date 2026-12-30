"""Where a siege engine stands best: what of the enemy it reaches from there, and how many of his shooters reach it.

  stands(places, targets, shooters, reach)   the places worth a thought, a Stand each: the one that reaches most without any of
                                             his shooters reaching it, the one that reaches more when one of them does, and so on
  in_reach(place, targets, reach)            the targets an engine there can shoot at, the most valuable first

`places` are the tiles on which the game lets her set the tent (ai/hands/engines.py, free_places): the engine stands on the tent's
first tile. A target is (x, y, value) - for a building the tile in its middle, from which the game measures -, a shooter (x, y,
reach). What a target is worth says whoever asks: this file knows distances only, the ones the game itself reckons with: as the
crow flies, in whole tiles (UpdateTrebuchet 0x00569410, acquireShootTarget 0x0054B0D0).

It does not say whether the engine pays. NOT in here: his men who walk to it, what stands between a low wall and a stone, and
that stones scatter more at a target that lies higher."""

import math
from collections import namedtuple
from itertools import accumulate

Stand = namedtuple("Stand", "place value shooters")
Stand.__doc__ = """A place for an engine: the tile, what all targets in its reach are worth, how many shooters reach it."""


def covers(x, y, reach, at):
    return (at[0] - x) ** 2 + (at[1] - y) ** 2 <= reach**2


def in_reach(place, targets, reach):
    """The targets an engine on this tile can shoot at, the most valuable first, among equals the nearest."""
    found = [one for one in targets if covers(one[0], one[1], reach, place)]
    return sorted(found, key=lambda one: (-one[2], math.dist(one[:2], place)))


def spread(circles, low, high):
    """For every row from low to high, tile by tile, the sum of the weights of all circles (x, y, reach, weight) that cover it. Only the
    two ends of a circle in a row are written down and then added up along the row: that costs the same however wide it is."""
    wide = high[0] - low[0] + 1
    rows = [[0] * (wide + 1) for _ in range(high[1] - low[1] + 1)]
    for x, y, reach, weight in circles:
        for row in range(max(low[1], y - reach), min(high[1], y + reach) + 1):
            half = math.isqrt(reach**2 - (row - y) ** 2)
            first, last = max(low[0], x - half), min(high[0], x + half)
            if first <= last:
                rows[row - low[1]][first - low[0]] += weight
                rows[row - low[1]][last - low[0] + 1] -= weight
    return [list(accumulate(row)) for row in rows]


def stands(places, targets, shooters, reach, home=None):
    """The places worth a thought, those fewest shooters reach first; every next one reaches more than all before it. Among equal
    ones it is the nearest to `home`, from where her engineers come. Empty when nothing is in reach from anywhere."""
    if not places:
        return []
    low = min(x for x, _ in places), min(y for _, y in places)
    high = max(x for x, _ in places), max(y for _, y in places)
    worth = spread([(x, y, reach, value) for x, y, value in targets], low, high)
    danger = spread([(x, y, far, 1) for x, y, far in shooters], low, high)
    best = {}
    for place in places:
        across, down = place[0] - low[0], place[1] - low[1]
        value, reached = worth[down][across], danger[down][across]
        way = math.dist(place, home) if home else 0
        if value > 0 and (reached not in best or (value, -way) > best[reached][:2]):
            best[reached] = value, -way, place
    found = []
    for reached in sorted(best):
        value, _, place = best[reached]
        if not found or value > found[-1].value:
            found.append(Stand(place, value, reached))
    return found
