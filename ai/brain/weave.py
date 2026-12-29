"""A way out of fire on which her men change direction every other tile.

READ in the game's code (prepareProjectileTarget): a shooter aims at the middle of the target's tile and as far ahead in its walking direction
as it gets while the arrow flies. Whoever turns meanwhile is not there. Measured on 08.11.2026 with a slave under an archer's fire, for
every tick a shot could have left (data/research/auge_plan/ausweichen_20261108/Ergebnis_Ausweichen.md): 12 tiles away 86 of 100 hit who
ran straight along the line of fire, 20 who turned every two tiles; across it 58 and 35. A step to the side costs no time: a tile
aslant takes as long as a straight one. Until 29.12.2026 her men went straight back from a house where there was no cover."""

import importlib.util
import os


def _beside(name):
    """A module that lies beside this file, loaded by its path as her starter loads this one."""
    path = os.path.join(os.path.dirname(os.path.abspath(__file__)), name + ".py")
    spec = importlib.util.spec_from_file_location("samurai_" + name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


ways = _beside("ways")

LEG = 2  # source: the same measurement - so many tiles from turn to turn; one leaves her hand no time to be late
HITS = 0.6  # source: the same, 35 against 58 of 100 across the line of fire, the lesser gain of the two


def apart(one, other):
    return max(abs(one[0] - other[0]), abs(one[1] - other[1]))


def corners(scene, tiles, side=1):
    """Where somebody turns who leaves over these tiles: up to the last one under fire, and then the end of them. Nothing where nobody
    shoots at him or a straight way costs him less. `side`: 1 or -1, to which side he turns first: so not all of them walk in one row."""
    tiles = list(dict.fromkeys(map(tuple, tiles)))
    last = max((n for n, tile in enumerate(tiles) if scene.harm(tile)), default=0)
    found, at, here = [], 0, tiles[0] if tiles else None
    while at < last:
        turn = _turn(scene, tiles, at, here, side)
        if turn is None:
            at = min(at + LEG, len(tiles) - 1)
            here = tiles[at]
            found.append(here)
            continue
        at, stops = turn
        found += stops
        here = stops[-1]
    if not any(stop not in tiles for stop in found):
        return []
    return [*found, tiles[-1]] if found[-1] != tiles[-1] else found


def _turn(scene, tiles, at, here, side):
    """(the number of the tile he is at then, the tiles he turns on) for the next bend, None where there is no room or nothing to gain."""
    for ahead, bend in ((2 * LEG, LEG), (LEG + 1, LEG)):  # a straight course, one aslant
        if at + ahead >= len(tiles):
            continue
        end, middle = tiles[at + ahead], tiles[at + bend]
        dx, dy = end[0] - tiles[at][0], end[1] - tiles[at][1]
        if 0 in (dx, dy) and max(abs(dx), abs(dy)) == ahead == 2 * LEG:
            off = (0, side * LEG) if dy == 0 else (side * LEG, 0)
        elif abs(dx) == abs(dy) == ahead == LEG + 1:
            off = (0, -dy // ahead) if side > 0 else (-dx // ahead, 0)
        else:
            continue
        out = middle[0] + off[0], middle[1] + off[1]
        legs = [_leg(scene, here, out), _leg(scene, out, end)]
        if None in legs:
            continue
        bent = sum(scene.harm(tile) for leg in legs for tile in leg)
        if HITS * bent < sum(scene.harm(tile) for tile in tiles[at + 1 : at + ahead + 1]):
            return at + ahead, [out, end]
    return None


def _leg(scene, one, other):
    """The tiles after `one` up to `other`, None where the game does not lead him there by the shortest way or a wall is near: an order heard
    in the middle of a step leads an assassin one tile beside his way, and he climbs what stands there (hands.Hands.order)."""
    if not ways.on_map(other):
        return None
    way = scene.map.way(ways.ASSASSIN, one, other)
    if not way or len(way.tiles) != apart(one, other) + 1:
        return None
    around = [(x + a, y + b) for x, y in way.tiles for a in (-1, 0, 1) for b in (-1, 0, 1)]
    if any(ways.on_map(tile) and scene.map.logic[ways.cell(tile)] & ways.WALL for tile in around):
        return None
    return way.tiles[1:]
