"""A way out of fire on which her men change direction every other tile.

READ in the game's code (prepareProjectileTarget): a shooter aims at the middle of the target's tile and as far ahead in its walking direction
as it gets while the arrow flies. Whoever turns meanwhile is not there. Measured on 08.11.2026 with a slave under an archer's fire, for
every tick a shot could have left (data/research/auge_plan/ausweichen_20261108/Ergebnis_Ausweichen.md): 12 tiles away 86 of 100 hit who
ran straight along the line of fire, 20 who turned every two tiles; across it 58 and 35. A step to the side costs no time: a tile
aslant takes as long as a straight one. Until 29.12.2026 her men went straight back from a house where there was no cover."""

import heapq
import importlib.util
import math
import os
import sys


def _beside(name):
    """A module that lies beside this file, loaded by its path as her starter loads this one."""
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


ways = _beside("ways")

LEG = 2  # source: the same measurement - so many tiles from turn to turn; one leaves her hand no time to be late
# So many of the hits are left where he turns by a right angle at least. Nobody asks here from which side they shoot at him
HITS = 0.42  # source: the same, 12 tiles away - the middle of 20 of 86 (from behind or before him) and 35 of 58 (from his side)
WIDE = (
    3  # source: own choice SAI 29.12.2026, not measured - so many tiles beside his way he may turn
)


def apart(one, other):
    return max(abs(one[0] - other[0]), abs(one[1] - other[1]))


def corners(scene, tiles, side=1):
    """Where somebody turns who leaves over these tiles: up to the first one behind the fire, and then the end of them. Nothing where
    nobody shoots at him or a straight way costs him less. `side`: 1 or -1, to which side he turns first: so not all walk in one row."""
    tiles = list(dict.fromkeys(map(tuple, tiles)))
    last = max((n for n, tile in enumerate(tiles) if scene.harm(tile)), default=0)
    if not last:
        return []
    goal = tiles[min(last + 1, len(tiles) - 1)]
    cost, found = _bends(scene, tiles[: last + 2], goal, side)
    if cost >= sum(scene.harm(tile) for tile in tiles[1 : last + 1]):
        return []
    return found if goal == tiles[-1] else [*found, tiles[-1]]


def _bends(scene, tiles, goal, side):
    """(what it costs him, the tiles he turns on) for the way to `goal` that costs least, in legs of LEG tiles near `tiles`. Until
    29.12.2026 only a piece that ran dead straight was bent: in the first match with it three men were shot on ways that ran now straight,
    now aslant, and hardly turned (belege/2026-12-29_partie-zickzack, wer_getroffen.txt)."""
    beside = range(-WIDE, WIDE + 1)
    near = {(x + a, y + b) for x, y in tiles for a in beside for b in beside}
    harm, free, start = {}, {}, tiles[0]

    def leg(tile, d, long):
        """The harm on so many steps that way, None where the game does not lead him so or a wall is near."""
        (dx, dy), total = ways.STEPS[d], 0.0
        for _ in range(long):
            if not scene.map.link[ways.cell(tile)] >> d & 1:
                return None
            tile = tile[0] + dx, tile[1] + dy
            if tile not in near:
                return None
            if tile not in harm:
                harm[tile], free[tile] = scene.harm(tile), _free(scene, tile)
            if not free[tile]:
                return None
            total += harm[tile]
        return total

    turns, count = range(len(ways.STEPS))[::side], 0
    heap, before, best, done = [(0.0, 0, 0, start, None)], {}, {}, set()
    while heap:
        cost, walked, _, tile, heading = heapq.heappop(heap)
        if (tile, heading) in done:
            continue
        done.add((tile, heading))
        if tile == goal:
            stops, at = [], (tile, heading)
            while at in before:
                stops.append(at[0])
                at = before[at]
            return cost, stops[::-1]
        for d in turns:
            dx, dy = ways.STEPS[d]
            for long in (LEG, 1):
                end = tile[0] + dx * long, tile[1] + dy * long
                # a shorter one only to come out where he is to go
                if (long < LEG and end != goal) or (end, d) in done:
                    continue
                hurts = leg(tile, d, long)
                if hurts is None:
                    continue
                bent = heading is not None and _across(heading, d)
                then = cost + hurts * (HITS if bent else 1.0), walked + long
                if (end, d) not in best or then < best[end, d]:
                    best[end, d], before[end, d] = then, (tile, heading)
                    count += 1
                    heapq.heappush(heap, (*then, count, end, d))
    return math.inf, []


def _across(one, other):
    """Whether these two of the eight ways to go are a right angle apart at least."""
    (a, b), (c, d) = ways.STEPS[one], ways.STEPS[other]
    return a * c + b * d <= 0


def _free(scene, tile):
    """Whether no wall stands on it or beside it: an order heard in the middle of a step leads an assassin one tile beside his way, and he
    climbs what stands there (hands.Hands.order)."""
    x, y = tile
    around = [(x + a, y + b) for a in (-1, 0, 1) for b in (-1, 0, 1)]
    return all(
        ways.on_map(one) and not scene.map.logic[ways.cell(one)] & ways.WALL for one in around
    )
