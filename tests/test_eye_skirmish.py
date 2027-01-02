"""ai/eye/eye.lua moves a group of hers that somebody comes at (skirmish): back to others, apart, forward again. Logic only, over the stand-in of
test_eye_steps_aside.py. Whether it wins fights is for a match to show."""

import math

import pytest
from test_eye_keeps_clear import ARAB_SWORD, ARCHER, ASSASSIN, RIDER, burn, keep
from test_eye_steps_aside import FIGHTS, HIS, LOGIC, WALL, WIDE, Game, named

MACE, KNIGHT = 26, 28  # source: UnitType.hpp
HERE, BEHIND = (110, 110), (92, 110)  # source: made up for these tests


@pytest.fixture
def game(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    return Game(tmp_path)


def group(game, first, many, tile, kind=ASSASSIN, **more):
    for nr in range(first, first + many):
        game.man(nr, tile, kind=kind, **more)


def come(game, first, many, tile, step=(-1, 0), kind=ARAB_SWORD):
    """So many of his take a step; the orders this brings."""
    orders = {}
    for at in (tile, (tile[0] + step[0], tile[1] + step[1])):
        group(game, first, many, at, kind=kind, owner=HIS)
        orders.update(game.look())
    return orders


def test_who_is_too_weak_falls_back_on_the_others_all_to_one_tile(game):
    for nr, x in enumerate((109, 110, 111), start=1):
        game.man(nr, (x, 110))
    group(game, 4, 7, BEHIND)
    assert come(game, 11, 5, (126, 110)) == dict.fromkeys((1, 2, 3), BEHIND)
    assert '"fell_back":1' in game.text() and '"clear_failed":0' in game.text()


def test_who_stands_still_drives_nobody_back(game):
    group(game, 1, 3, HERE)
    group(game, 4, 7, BEHIND)
    group(game, 11, 5, (126, 110), owner=HIS, kind=ARAB_SWORD)
    assert game.look() == [] == game.look()


def test_who_is_strong_enough_stands(game):
    group(game, 1, 9, HERE)
    assert come(game, 11, 3, (126, 110)) == {}


def test_nobody_falls_back_when_he_has_them_before_they_get_there(game):
    group(game, 1, 3, HERE)
    group(game, 4, 7, (80, 110))
    orders = come(game, 11, 4, (113, 110), kind=KNIGHT)
    assert (80, 110) not in orders.values()


def test_nobody_falls_back_past_him(game):
    group(game, 1, 3, HERE)
    group(game, 4, 7, (135, 110))
    assert (135, 110) not in come(game, 12, 5, (126, 110)).values()


def test_together_they_go_at_him_and_home_when_he_is_gone(game):
    group(game, 1, 3, HERE)
    group(game, 4, 7, BEHIND)
    come(game, 11, 3, (118, 110))
    assert '"fell_back":1' in game.text()
    group(game, 1, 3, BEHIND)
    orders = come(game, 11, 3, (108, 110))
    assert set(orders) == set(range(1, 11)) and set(orders.values()) == {(108, 110)}
    assert '"pushed":1' in game.text()
    group(game, 11, 3, (139, 139), owner=HIS, kind=ARAB_SWORD)
    group(game, 1, 10, BEHIND)
    assert dict(game.look()) == dict.fromkeys((1, 2, 3), HERE)


def test_they_go_after_him_when_he_turns_away_and_wait_while_he_stands(game):
    group(game, 1, 3, HERE)
    group(game, 4, 7, BEHIND)
    come(game, 11, 3, (117, 110))
    group(game, 1, 3, BEHIND)
    game.tick += 100  # the clock of the stand-in: he has not moved for long
    assert game.look() == []
    orders = come(game, 11, 3, (117, 110), step=(1, 0))
    assert set(orders.values()) == {(117, 110)} and len(orders) == 10


def test_too_weak_to_go_after_him_they_wait_until_he_is_gone(game):
    group(game, 1, 3, HERE)
    group(game, 4, 7, BEHIND)
    come(game, 11, 3, (117, 110))
    group(game, 1, 3, BEHIND)
    for nr in range(4, 11):
        game.man(nr, (30, 100))
    assert come(game, 11, 3, (117, 110), step=(1, 0)) == {}


def test_shooters_do_not_go_at_him_hand_to_hand(game):
    group(game, 1, 2, HERE)
    game.man(3, HERE, kind=RIDER)
    group(game, 4, 7, BEHIND)
    come(game, 11, 3, (117, 110))
    group(game, 1, 2, BEHIND)
    game.man(3, BEHIND, kind=RIDER)
    orders = come(game, 11, 3, (108, 110))
    assert 3 not in orders and {1, 2} <= set(orders)


def test_others_who_would_not_be_enough_are_no_help(game):
    group(game, 1, 3, HERE)
    group(game, 4, 2, BEHIND)
    assert BEHIND not in come(game, 11, 5, (126, 110)).values()


def test_who_falls_back_does_only_that(game):
    group(game, 1, 3, HERE, kind=RIDER)
    group(game, 4, 9, BEHIND)
    assert set(come(game, 13, 4, (117, 110)).values()) == {BEHIND}


def test_on_their_way_apart_they_hear_nothing_new(game):
    group(game, 1, 4, HERE, kind=RIDER)
    orders = come(game, 11, 5, (130, 110), kind=KNIGHT)
    for nr, tile in orders.items():
        game.man(
            nr, (110, 110 + (1 if tile[1] > 110 else -1) * nr % 3), to=tile, step=8, kind=RIDER
        )
    assert come(game, 11, 5, (127, 110), kind=KNIGHT) == {}


def test_shooters_part_to_two_sides_and_only_whom_he_walks_at_runs_on(game):
    group(game, 1, 4, HERE, kind=RIDER)
    orders = come(game, 11, 5, (130, 110), kind=KNIGHT)
    sides = sorted(set(orders.values()), key=lambda tile: tile[1])
    assert set(orders) == {1, 2, 3, 4} and len(sides) == 2
    assert sides[0][1] < 110 < sides[1][1] and '"split":1' in game.text()
    for nr, tile in orders.items():
        game.man(nr, tile, kind=RIDER)
    up = {nr for nr, tile in orders.items() if tile == sides[0]}
    foe = (sides[0][0] + 8, sides[0][1])
    ran = come(game, 11, 5, foe, kind=KNIGHT)
    assert set(ran) == up, "the others stand and shoot"
    assert '"split":1' in game.text(), "the halves are not parted again"
    assert all(math.dist(tile, foe) > math.dist(sides[0], foe) for tile in ran.values())


def test_faster_shooters_get_away_each_for_himself(game):
    group(game, 1, 4, HERE, kind=RIDER)
    assert come(game, 11, 5, (130, 110)) == {}
    assert '"split":0' in game.text()


def test_shooters_who_are_slower_close_up_instead_of_parting(game):
    game.man(1, (108, 110), kind=ARCHER)
    game.man(2, (110, 110), kind=ARCHER)
    game.man(3, (112, 110), kind=ARCHER)
    assert set(come(game, 11, 5, (130, 110), kind=KNIGHT).values()) == {HERE}
    assert '"split":0' in game.text()


def test_fighters_without_help_close_up(game):
    game.man(1, (107, 110))
    game.man(2, (110, 110))
    game.man(3, (113, 110))
    assert come(game, 11, 5, (130, 110)) == {1: HERE, 3: HERE}


def test_at_her_keep_they_stand(game):
    keep(game, (100, 100))
    group(game, 1, 3, HERE)
    group(game, 4, 7, BEHIND)
    assert come(game, 11, 5, (126, 110)) == {}


@pytest.mark.parametrize(
    "more", [{"told": 1}, {"climbs": 1}, {"status": FIGHTS}, {"to": (125, 110)}]
)
def test_who_has_something_else_to_do_is_left_alone(game, more):
    group(game, 1, 3, HERE, **more)
    group(game, 4, 7, BEHIND)
    assert not set(come(game, 11, 5, (126, 110))) & {1, 2, 3}


def test_an_order_of_her_brain_ends_it(game):
    group(game, 1, 3, HERE)
    group(game, 4, 7, BEHIND)
    come(game, 11, 5, (126, 110))
    group(game, 1, 3, (105, 110), to=(105, 90), step=8)
    assert come(game, 11, 5, (124, 110)) == {}
    group(game, 1, 3, (105, 90))
    group(game, 11, 5, (139, 139), owner=HIS, kind=ARAB_SWORD)
    assert game.look() == [], "nobody calls them back to where they stood"


def test_out_of_a_fire_first(game):
    group(game, 1, 3, HERE)
    group(game, 4, 7, BEHIND)
    come(game, 11, 5, (126, 110))
    group(game, 1, 3, (104, 110))
    burn(game, 7, (104, 110))
    game.tick += 100  # the clock of the stand-in: he stands
    orders = dict(game.look())
    assert set(orders) == {1, 2, 3}
    assert all(math.dist(tile, (104, 110)) > 1 for tile in orders.values())


def test_nobody_falls_back_onto_a_wall(game):
    game.put(LOGIC + 4 * (BEHIND[1] * WIDE + BEHIND[0]), "<i", WALL)
    group(game, 1, 3, HERE)
    group(game, 4, 7, BEHIND)
    assert BEHIND not in come(game, 11, 5, (126, 110)).values()


def test_his_men_are_forgotten_with_the_match(game):
    group(game, 1, 3, HERE)
    group(game, 4, 7, BEHIND)
    come(game, 11, 5, (126, 110))
    game.put(named("VIEW"), "<i", 0)
    assert game.look() == []
    game.put(named("VIEW"), "<i", named("MATCH"))
    group(game, 1, 3, BEHIND)
    group(game, 11, 5, (139, 139), owner=HIS, kind=ARAB_SWORD)
    assert game.look() == [], "nobody goes back to where he stood in the last match"
