"""Where her assassins wait for their next strike: in pairs out at her farms and workplaces (ai/brain/lookout.py)."""

import os

from test_brain_army import load

lookout, raid = load("lookout"), load("raid")
FARM, HUT = (
    32,
    3,
)  # source: tests/test_brain_raid.py - the numbers of the game's own list of buildings
HOME = (200, 200)
WORTH = raid.WORTH[FARM]


def farm(number, right, down=0, kind=FARM, burns=False):
    """A farm of hers so many tiles to the right of her keep and below it."""
    return raid.House(number, 2, kind, (HOME[0] + right, HOME[1] + down), burns, 100)


def land(*farms):
    """({number: house}, {number: the tile before its door})."""
    houses = {house.number: house for house in farms}
    return houses, {nr: (h.corner[0] + 1, h.corner[1] + 3) for nr, h in houses.items()}


def places(farms, number, **more):
    houses, doors = land(*farms)
    found = lookout.places(houses, doors, HOME, number, **more)
    by_door = {door: nr for nr, door in doors.items()}
    return [by_door[tile] for tile in found]


def test_the_first_pair_waits_where_it_covers_most_and_the_next_one_at_what_is_left():
    west, east = [farm(1, -30), farm(2, -33)], [farm(3, 30), farm(4, 30, 6), farm(5, 30, 12)]
    assert places(west + east, 1) == [4] or places(west + east, 1)[0] in (3, 4, 5)
    first, second = places(west + east, 2)
    assert first in (3, 4, 5) and second in (1, 2)
    # nothing is left to be seen: no third pair waits for nothing
    assert len(places(west + east, 7)) == 2


def test_what_somebody_at_her_keep_sees_needs_no_pair_and_no_farm_is_too_far_out():
    near, far = farm(1, lookout.SEEN), farm(2, lookout.SEEN + 1)
    assert places([near], 1) == [] and places([far], 1) == [2]
    # the door of the near one will do for the far one: a step less from her keep
    assert places([near, far], 2) == [1]
    # probe 35 of 27.12.2026: with nobody farther out than 36 tiles 46 farms fell, which stood 40 to 70 tiles out
    assert places([farm(3, 70)], 1) == [3]
    # as much to be seen here as there: the nearer one
    assert places([farm(3, 70), farm(4, -40)], 1) == [4]


def test_nobody_waits_beside_a_fire():
    burning = farm(1, 30, burns=True)
    beside, apart = farm(2, 30, 5), farm(3, 30, 12)
    assert places([burning, beside, apart], 3) == [3]


def test_a_place_where_farms_fell_of_late_counts_for_more():
    left, right = [farm(1, -30)], [farm(2, 30), farm(3, 33)]
    assert places(left + right, 1)[0] in (2, 3)
    fell = [(HOME[0] - 34, HOME[1])]
    assert places(left + right, 1, lately=fell * 2) == [1]


def test_a_pair_stays_until_another_place_covers_clearly_more():
    few, many = [farm(1, -30), farm(2, -33)], [farm(3, 30), farm(4, 33), farm(5, 30, 5)]
    houses, doors = land(*few, farm(6, 30, kind=FARM), farm(7, 33))
    old = [doors[1]]
    # two here, two there: they stay where they are
    assert lookout.places(houses, doors, HOME, 1, old=old) == old
    houses, doors = land(*few, *many)
    assert lookout.places(houses, doors, HOME, 1, old=old)[0] in {doors[nr] for nr in (3, 4, 5)}
    assert 3 / 2 > lookout.STAYS > 1


def test_the_men_are_shared_out_evenly_and_the_nearest_go():
    tiles = [(230, 200), (170, 200)]
    at = {1: (228, 200), 2: (200, 200), 3: (171, 200), 4: (172, 200), 5: (229, 201)}
    shared = lookout.share(tiles, sorted(at), at, {})
    assert shared == {1: tiles[0], 5: tiles[0], 2: tiles[0], 3: tiles[1], 4: tiles[1]}
    # who waits there already stays, wherever he stands now
    again = lookout.share(tiles, sorted(at), {**at, 3: (229, 200)}, shared)
    assert again == shared
    assert lookout.share([], [1, 2], at, {}) == {}
    # and no more at one place than it takes
    few = lookout.share(tiles, sorted(at), at, {}, 1)
    assert sorted(few.values()) == sorted(tiles)


def seen(tick, *farms, men=4):
    houses, doors = land(*farms)
    return {
        "tick": tick,
        "home": HOME,
        "me": 2,
        "mine": houses,
        "doors": doors,
        "positions": dict.fromkeys(range(1, men + 1), HOME),
    }


def test_they_wait_there_in_pairs_and_come_home_when_an_army_comes():
    watch, farms = lookout.Lookouts(), (farm(1, -30), farm(2, 30))
    told = watch.told(seen(1000, *farms), [1, 2, 3, 4])
    assert sorted(told) == [1, 2, 3, 4] and len(set(told.values())) == 2
    assert all(list(told.values()).count(tile) == lookout.PAIR for tile in told.values())
    assert watch.told(seen(1010, *farms), [1, 2, 3, 4], needless=True) == {} == watch.at
    # without farms, or without anybody who has nothing else to do, nobody waits anywhere
    assert watch.told(seen(1020), [1, 2]) == {}
    assert watch.told(seen(1030, *farms), []) == {}


def test_she_looks_for_better_places_only_now_and_then_or_when_something_changed():
    watch, west, east = lookout.Lookouts(), farm(1, -30), [farm(2, 30), farm(3, 33)]
    assert set(watch.told(seen(1000, west), [1, 2]).values()) == {land(west)[1][1]}
    # two farms more on the other side: they walk there when she looks the next time
    now = seen(1000 + lookout.ANEW - 1, west, *east)
    assert set(watch.told(now, [1, 2]).values()) == {land(west)[1][1]}
    later = seen(1000 + lookout.ANEW, west, *east)
    assert set(watch.told(later, [1, 2]).values()) < {land(*east)[1][nr] for nr in (2, 3)}
    # more of them, or a fire beside them: at once
    assert len(set(watch.told(dict(later, tick=later["tick"] + 1), [1, 2, 3, 4]).values())) == 2
    burning = seen(later["tick"] + 2, farm(1, -30, burns=True), *east)
    assert land(west)[1][1] not in watch.told(burning, [1, 2, 3, 4]).values()


def test_the_numbers_are_those_of_the_modules_they_come_from():
    army, situation = load("army"), load("situation")
    assert lookout.SEEN == situation.ASSASSIN_SEEN
    assert lookout.ANEW == army.strike.SURVEY
    two, one = {army.ASSASSIN: lookout.PAIR}, {army.ASSASSIN: 1}
    assert army.battle.fight(two, one, army.FIGHT) == (two, {})
    assert army.battle.fight(one, one, army.FIGHT) == ({}, {})
    assert os.path.exists(army.lookout.__file__)


def test_however_many_wait_no_more_than_a_pair_stands_at_one_door():
    # match 20261230T215724Z: 33 of them at three doors, 12 at that of her granary
    watch, farms = lookout.Lookouts(), (farm(1, -30), farm(2, 30))
    men = list(range(1, 21))
    crowd = dict(seen(1000, *farms), positions=dict.fromkeys(men, HOME))
    told = watch.told(crowd, men)
    assert (
        sorted(list(told.values()).count(tile) for tile in set(told.values())) == [lookout.PAIR] * 2
    )
