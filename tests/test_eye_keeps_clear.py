"""ai/eye/eye.lua takes her men out of danger in the tick in which it is there (keep_clear): fire, fire throwers, slingers, stronger ones who
come at them. Logic only, over the stand-in of test_eye_steps_aside.py. Whether it saves them is for a match to show."""

import math

import pytest
from test_eye_steps_aside import FIGHTS, FIRE, HERS, HIS, MATE, WALL, WIDE, Game, named

BUILDINGS, BUILDING_SIZE = named("BUILDINGS"), named("BUILDING_SIZE")  # source: ai/eye/eye.lua
LOGIC = named("LOGIC")  # source: ai/eye/eye.lua
ARCHER, SPEAR, SWORD = 22, 24, 27  # source: UnitType.hpp
SLINGER, ASSASSIN, RIDER, ARAB_SWORD, THROWER = 72, 73, 74, 75, 76  # source: UnitType.hpp
HERE = (110, 110)  # source: made up for these tests


@pytest.fixture
def game(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    return Game(tmp_path)


def burn(game, nr, tile, state=2):
    game.shot(nr, tile, tile, kind=FIRE, state=state)


def keep(game, tile, owner=HERS):
    game.put(named("BUILDING_COUNT"), "<i", 3)
    at = BUILDINGS + 2 * BUILDING_SIZE
    game.put(at + 208, "<HHHH", 1, 41, 0, owner)
    game.put(at + 0xEE, "<hh", *tile)


def farther(goal, foe, than=HERE):
    return math.dist(goal, foe) > math.dist(than, foe)


@pytest.mark.parametrize("kind", [ARCHER, ASSASSIN, RIDER, ARAB_SWORD, 71])
def test_who_stands_beside_a_flame_leaves_it_once_and_comes_back_when_it_is_out(game, kind):
    game.man(1, HERE, kind=kind)
    burn(game, 7, (111, 110))
    ((nr, goal),) = game.look()
    assert nr == 1 and max(abs(goal[0] - 111), abs(goal[1] - 110)) > 1
    assert game.look() == [], "he is on his way"
    game.man(1, goal, kind=kind)
    assert game.look() == [], "it still burns where he stood"
    burn(game, 7, (111, 110), state=0)
    assert game.look() == [(1, HERE)]
    assert '"cleared":1' in game.text() and '"clear_failed":0' in game.text()


@pytest.mark.parametrize("kind", [ARCHER, RIDER])
@pytest.mark.parametrize("to", [None, (118, 110)])
def test_her_shooters_give_way_to_a_slower_swordsman_standing_or_walking(game, kind, to):
    foe = (116, 110)
    game.man(1, HERE, to=to, step=5, kind=kind)
    game.man(2, foe, kind=ARAB_SWORD, owner=HIS)
    ((nr, goal),) = game.look()
    assert nr == 1 and farther(goal, foe)


def test_he_goes_on_to_where_he_was_going_when_the_danger_is_gone(game):
    game.man(1, HERE, to=(118, 110), step=5, kind=RIDER)
    game.man(2, (116, 110), kind=ARAB_SWORD, owner=HIS)
    ((_, goal),) = game.look()
    game.man(2, (139, 139), kind=ARAB_SWORD, owner=HIS)
    game.man(1, goal, kind=RIDER)
    assert game.look() == [(1, (118, 110))]


def test_an_archer_does_not_run_from_whom_he_cannot_outrun(game):
    game.man(1, HERE, kind=ARCHER)
    game.man(2, (114, 110), kind=28, owner=HIS)  # source: UnitType.hpp - a knight
    assert game.look() == []


def test_who_stands_in_reach_of_a_fire_thrower_or_a_slinger_he_outranges_leaves(game):
    game.man(1, HERE, kind=RIDER)
    game.man(2, (130, 110), kind=SLINGER, owner=HIS)
    ((_, goal),) = game.look()
    assert farther(goal, (130, 110))
    game.man(1, HERE, kind=ASSASSIN)
    assert game.look() == [], (
        "a slinger's reach is nothing an assassin gains by leaving at every stone"
    )
    game.man(2, (120, 110), kind=THROWER, owner=HIS)
    ((_, goal),) = game.look()
    assert farther(goal, (120, 110))


def test_a_lone_assassin_leaves_two_who_come_and_many_stand(game):
    game.man(1, HERE)
    game.man(2, (116, 110), kind=ARAB_SWORD, owner=HIS)
    assert len(game.look()) == 1
    for nr in range(3, 8):
        game.man(nr, (109, 109))
    game.man(1, HERE)
    game.man(9, HERE)
    assert 9 not in dict(game.look())


def test_near_her_keep_an_assassin_stands_and_an_archer_gives_way(game):
    keep(game, (100, 100))
    game.man(1, HERE)
    game.man(2, (116, 110), kind=ARAB_SWORD, owner=HIS)
    assert game.look() == []
    game.man(3, HERE, kind=ARCHER)
    assert [nr for nr, _ in game.look()] == [3]


def test_somebody_elses_keep_is_not_hers(game):
    keep(game, (100, 100), owner=HIS)
    game.man(1, HERE)
    game.man(2, (116, 110), kind=ARAB_SWORD, owner=HIS)
    assert len(game.look()) == 1


@pytest.mark.parametrize(
    "more", [{"told": 1}, {"climbs": 1}, {"status": FIGHTS}, {"owner": MATE}, {"kind": 1}]
)
def test_who_goes_on_with_what_he_does(game, more):
    game.man(1, HERE, **{"kind": RIDER, **more})
    game.man(2, (114, 110), kind=ARAB_SWORD, owner=HIS)
    assert game.look() == []


def test_a_squad_on_its_way_to_a_lord_is_not_turned_back(game):
    game.man(1, HERE, to=(125, 110), step=5)
    game.man(2, (116, 110), kind=ARAB_SWORD, owner=HIS)
    burn(game, 7, (111, 110))
    assert game.look() == []


def test_a_friend_is_no_danger(game):
    game.man(1, HERE, kind=RIDER)
    game.man(2, (114, 110), kind=ARAB_SWORD, owner=MATE)
    assert game.look() == []


def test_nobody_leaves_a_wall_and_nobody_goes_onto_one(game):
    game.man(1, HERE, kind=ARCHER)
    game.man(2, (116, 110), kind=SWORD, owner=HIS)
    game.put(LOGIC + 4 * (110 * WIDE + 110), "<i", WALL)
    assert game.look() == []
    game.put(LOGIC + 4 * (110 * WIDE + 110), "<i", 0)
    for x in (109, 110, 111):
        for y in (109, 111):
            game.put(LOGIC + 4 * (y * WIDE + x), "<i", WALL)
    game.put(LOGIC + 4 * (110 * WIDE + 109), "<i", WALL)
    assert game.look() == [], "the only way left leads at him"


def test_an_order_of_her_brain_is_not_taken_back(game):
    game.man(1, HERE)
    burn(game, 7, (111, 110))
    ((_, goal),) = game.look()
    game.man(1, goal, to=(90, 90), step=5)
    burn(game, 7, (111, 110), state=0)
    assert game.look() == [] == game.look()
    game.man(1, (90, 90))
    assert game.look() == [], "he stays where her brain has sent him"


def test_in_a_match_over_the_network_nobody_goes(game):
    game.put(named("GAME_MODE"), "<i", 1)
    game.man(1, HERE)
    burn(game, 7, (111, 110))
    game.man(2, (116, 110), kind=ARAB_SWORD, owner=HIS)
    assert game.look() == []


def test_so_many_look_for_a_safe_tile_in_one_tick_and_the_others_in_the_next(game):
    for nr in range(1, 19):
        game.man(nr, HERE, kind=RIDER)
    game.man(19, (116, 110), kind=ARAB_SWORD, owner=HIS)
    went = [{nr for nr, _ in game.look()} for _ in range(4)]
    assert [len(those) for those in went] == [named("AT_ONCE")] * 2 + [2, 0]
    assert set().union(*went) == set(range(1, 19))


def test_what_breaks_off_is_counted(game):
    game.man(1, HERE)
    burn(game, 7, (111, 110))
    game.breaks = True
    assert game.look() == []
    assert '"clear_failed":1' in game.text() and '"reflex":' in game.text()


def test_who_finds_no_way_out_does_not_keep_the_others_from_looking(game):
    for x in (109, 110, 111):
        for y in (109, 110, 111):
            if (x, y) != HERE:
                game.put(LOGIC + 4 * (y * WIDE + x), "<i", WALL)
    for nr in range(1, 1 + named("AT_ONCE")):
        game.man(nr, HERE, kind=RIDER)
    game.man(15, (112, 114), kind=RIDER)
    game.man(19, (116, 110), kind=ARAB_SWORD, owner=HIS)
    assert game.look() == []
    assert [nr for nr, _ in game.look()] == [15]
