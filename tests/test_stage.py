"""ai/record/stage.py lays the ground of a recorded match as it was at a tick, for her own code to read. Logic only: the track is written by hand.
That it agrees with real castles is measured with 35 saved games (0 of 80,400 tiles differ in their steps, bits or height)."""

import math

import pytest
from test_fates import (
    ARCHER,
    ASSASSIN,
    FARM,
    HERS,
    HIS,
    POST,
    ground,
    load,
    man,
    text_of,
    track,
    ways,
)

stage = load("stage")
TOWER = 78  # source: BuildingType.hpp
MIDDLE = (200, 200)  # source: made up for these tests


def numbers():
    return {
        track.tile_of(number): number for number in range(80400)
    }  # source: ai/eye/eye.lua TILES


def laid(*parts, **more):
    return stage.Stage(track.Track([text_of(*parts, **more)]), {HERS})


@pytest.fixture(scope="module")
def plain():
    return ground()


def across(stands, tick):
    return stands.lay(tick).lay().way(ASSASSIN, (190, 200), (210, 200))


def test_the_ground_is_that_of_the_tick_and_not_of_the_beginning_nor_of_the_end(plain):
    # at tick 500 a wall is built right across, at tick 900 a hole is shot into it
    wall, at = {(200, y) for y in range(140, 260)}, numbers()
    before, after, shot = (
        track.Track([text_of({100: ground(walls=one)})]).ground(100)
        for one in ((), wall, wall - {(200, 230)})
    )
    built = [
        "m %d %x %x %x" % (at[tile], *after[tile])
        for tile in sorted(after)
        if after[tile] != before[tile]
    ]
    hole = [
        "m %d %x %x %x" % (at[tile], *shot[tile])
        for tile in sorted(shot)
        if shot[tile] != after[tile]
    ]
    stands = laid({100: plain, 500: built, 900: hole})
    assert len(across(stands, 499).tiles) == 21
    assert across(stands, 500) is None
    assert (200, 230) in across(stands, 900).tiles
    assert across(stands, 700) is None and len(across(stands, 499).tiles) == 21, "and back again"


def test_a_house_is_on_the_ground_from_the_tick_it_stood_to_the_tick_it_went(plain):
    stands = laid({100: plain, 300: ["b 7 70 %d %d 198 198 2000" % (HIS, TOWER)], 600: ["v 7"]})
    corner = ways.cell((198, 198))
    for tick, kind in ((299, 0), (300, TOWER), (599, TOWER), (600, 0)):
        assert stands.lay(tick).lay().kind[corner] == kind, tick


def test_a_farm_bears_its_number_on_its_fields_too():
    corner, hops = (100, 100), {(103, 102): (0, ways.HOPS, 8), (108, 108): (0, 0, 8)}
    tiles = stage.cells_of(31, corner, hops)  # source: BuildingType.hpp, a hops farm
    assert (
        (103, 102) in tiles
        and (108, 108) not in tiles
        and set(stage.cells_of(FARM, corner, {})) < set(tiles) | {(103, 102)}
    )
    assert len(stage.cells_of(FARM, corner, {})) == 9


def test_an_enemy_is_dangerous_from_where_he_stood_at_that_tick(plain):
    away = {500: ["j 2 200 100"]}
    stands = laid(
        {
            100: [
                man(2, ARCHER, POST, HIS),
                man(1, ASSASSIN, MIDDLE),
                man(3, ARCHER, (201, 200)),
                *plain,
            ]
        },
        away,
    )
    near, gone = stands.scene(400, [MIDDLE]), stands.scene(500, [MIDDLE])
    assert near.harm(MIDDLE) > 0, (
        "hers beside him harms nobody, the enemy %d tiles away does" % math.dist(POST, MIDDLE)
    )
    assert gone.harm(MIDDLE) == 0
    assert stands.scene(400, [MIDDLE]).harm(MIDDLE) == near.harm(MIDDLE)


def test_flames_burn_whoever_stands_in_them(plain):
    stands = laid({100: plain, 300: ["f %d %d" % MIDDLE], 400: ["e %d %d" % MIDDLE]})
    assert (
        stands.scene(300, [MIDDLE]).harm(MIDDLE) >= 100
    )  # source: shc-lexicon army_rules.json, health a tick
    assert stands.scene(299, [MIDDLE]).harm(MIDDLE) == stands.scene(400, [MIDDLE]).harm(MIDDLE) == 0


def test_without_the_ground_there_is_no_scene():
    stands = laid({100: [man(2, ARCHER, POST, HIS)]})
    assert stands.lay(200) is None and stands.scene(200, [MIDDLE]) is None
