"""A way out of fire with a turn every other tile (ai/brain/weave.py)."""

import importlib.util
import itertools
import pathlib

import open_ground
import pytest

PATH = pathlib.Path(__file__).parents[1] / "ai" / "brain" / "weave.py"
spec = importlib.util.spec_from_file_location("samurai_weave", PATH)
weave = importlib.util.module_from_spec(spec)
spec.loader.exec_module(weave)


def everywhere(_tile):
    return 5.0


class Fire:
    """A meadow of 81 tiles a side - no value of the game, only room for these ways - on which `harm` says who is shot at."""

    def __init__(self, harm=everywhere, walls=()):
        ground = open_ground.Ground((150, 150), (230, 230), walls)
        ground._read()
        self.map, self.harm = ground.lines.map, harm


def straight(number, step=(1, 0)):
    return [(170 + n * step[0], 190 + n * step[1]) for n in range(number)]


def walked(start, stops):
    """Every tile he comes over, aslant until he is in line."""
    way = [start]
    for stop in stops:
        while way[-1] != stop:
            way.append(tuple(a + (b > a) - (b < a) for a, b in zip(way[-1], stop, strict=True)))
    return way


def longest(tiles):
    """How many steps in one direction he takes one after the other at the most."""
    steps = [(b[0] - a[0], b[1] - a[1]) for a, b in itertools.pairwise(tiles)]
    return max(sum(1 for _ in run) for _, run in itertools.groupby(steps))


@pytest.mark.parametrize("step", [(1, 0), (-1, 0), (0, 1), (0, -1)])
def test_he_turns_every_other_tile_and_is_out_as_soon_as_on_the_straight_way(step):
    way = straight(17, step)
    stops = weave.corners(Fire(), way)
    tiles = walked(way[0], stops)
    assert stops[-1] == way[-1] and len(tiles) == len(way)
    assert longest(tiles) == weave.LEG


def test_aslant_he_bends_too_where_that_costs_him_less_than_the_longer_way():
    way = straight(13, (1, 1))
    tiles = walked(way[0], weave.corners(Fire(), way))
    assert len(way) < len(tiles)
    assert weave.HITS * len(tiles) < len(way)


def test_two_men_do_not_turn_to_the_same_side():
    way, fire = straight(9), Fire()
    assert weave.corners(fire, way, 1)[0] != weave.corners(fire, way, -1)[0]


def test_he_walks_straight_where_nobody_shoots():
    assert weave.corners(Fire(lambda _tile: 0.0), straight(17)) == []
    assert weave.corners(Fire(), []) == []


def test_behind_the_last_tile_under_fire_he_turns_no_more():
    way = straight(30)
    under_fire = way[:9]
    stops = weave.corners(Fire(lambda tile: 5.0 * (tile[0] <= under_fire[-1][0])), way)
    bent = [stop for stop in stops if stop not in way]
    assert bent and max(bent)[0] < under_fire[-1][0] + 2 * weave.LEG and stops[-1] == way[-1]


def test_he_does_not_bend_into_more_fire_than_he_leaves():
    way = straight(17)
    assert weave.corners(Fire(lambda tile: 5.0 if tile in way else 50.0), way) == []


def test_beside_a_wall_he_walks_straight():
    """An order heard in the middle of a step leads an assassin one tile beside his way, and he climbs what stands there."""
    way = straight(17)
    walls = {(x, y + side) for x, y in way for side in (-3, 3)}
    assert weave.corners(Fire(walls=walls), way) == []


def test_on_a_way_that_runs_now_straight_now_aslant_he_turns_as_well():
    """The way of one of her men in a match: he was shot on it without having turned."""
    steps = (
        [(-1, -1)] * 5 + [(1, -1)] * 2 + [(1, 0), (1, -2), (1, -1), (1, 0), (0, -1)] + [(1, -1)] * 2
    )
    way = [(200, 200)]
    for dx, dy in steps:
        way += [(way[-1][0], way[-1][1] - 1)] * (dy == -2)
        way.append((way[-1][0] + dx, way[-1][1] + (dy if dy != -2 else -1)))
    tiles = walked(way[0], weave.corners(Fire(), way))
    assert tiles[-1] == way[-1] and longest(tiles) == weave.LEG
    assert all(min(weave.apart(tile, one) for one in way) <= weave.WIDE for tile in tiles)


def test_only_a_right_angle_counts_as_a_turn():
    """That is what was measured. Half of it was not, so a way of such half turns is worth no more than a straight one."""
    for one, (a, b) in enumerate(weave.ways.STEPS):
        across = [other for other, (c, d) in enumerate(weave.ways.STEPS) if a * c + b * d <= 0]
        assert [other for other in range(8) if weave._across(one, other)] == across
    tiles = walked((170, 190), weave.corners(Fire(), straight(13, (1, 1))))
    legs = [(b[0] - a[0], b[1] - a[1]) for a, b in zip(tiles[::2], tiles[2::2], strict=False)]
    assert all(a[0] * b[0] + a[1] * b[1] <= 0 for a, b in itertools.pairwise(legs[:-1]))
