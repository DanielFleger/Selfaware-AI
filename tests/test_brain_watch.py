"""SamurAI's watch (ai/brain/watch.py): how units move from one view to the next, who moves together, where a band
is heading and where a way is shot at."""

import importlib.util
from pathlib import Path

import pytest

PATH = Path(__file__).resolve().parent.parent / "ai" / "brain" / "watch.py"
spec = importlib.util.spec_from_file_location("samurai_watch", PATH)
watch = importlib.util.module_from_spec(spec)
spec.loader.exec_module(watch)

SWORDSMAN, ARCHER = (
    75,
    70,
)  # source: ai/brain/army.py, the unit types of the Arabian swordsman and archer


def unit(nr, owner, at, kind=SWORDSMAN):
    return {"nr": nr, "owner": owner, "type": kind, "x": at[0], "y": at[1]}


def test_how_a_unit_moves_is_where_it_stood_at_her_view_before_against_where_it_stands_now():
    seen = watch.Watch()
    assert (
        seen.look(100, [unit(1, 4, (200, 100)), unit(2, 4, (50, 50))]) == {}
    )  # her first list: nothing known
    moves = seen.look(140, [unit(1, 4, (198, 101)), unit(2, 4, (50, 50)), unit(3, 4, (9, 9))])
    assert moves == {1: (-0.05, 0.025), 2: (0.0, 0.0)}  # unit 3 is new: nothing known of it
    assert watch.walks(moves[1]) and not watch.walks(moves[2]) and not watch.walks(None)
    assert round(watch.pace(moves[1]), 4) == round((0.05**2 + 0.025**2) ** 0.5, 4)


def test_a_slot_that_changed_hands_or_jumped_is_no_walk_and_an_old_list_tells_nothing():
    seen = watch.Watch()
    seen.look(100, [unit(1, 4, (200, 100)), unit(2, 4, (50, 50)), unit(3, 4, (10, 10))])
    moves = seen.look(
        140,
        [
            unit(1, 3, (200, 100)),  # the slot belongs to another place now
            unit(2, 4, (50, 50), kind=ARCHER),  # ... or holds another kind of unit
            unit(3, 4, (60, 10)),  # 50 tiles in 40 ticks: nobody walks that fast
        ],
    )
    assert moves == {}
    # a list older than her memory, a tick that is not later, and the list after such a break
    assert seen.look(140 + watch.MEMORY + 1, [unit(3, 4, (61, 10))]) == {}
    assert seen.look(100, [unit(3, 4, (61, 10))]) == {}
    assert seen.look(120, [unit(3, 4, (62, 10))]) == {3: (0.05, 0.0)}


def test_units_of_one_place_that_stand_in_a_chain_are_a_band_and_the_largest_comes_first():
    east = [
        unit(10 + i, 4, (300 + 8 * i, 100)) for i in range(3)
    ]  # each eight tiles from the next: one chain
    alone = unit(20, 4, (300 + 16 + 9, 100))  # nine tiles beyond its end
    other = unit(30, 3, (301, 100))  # another place's unit among them is no member
    archers = [unit(40 + i, 4, (100, 200 + i), kind=ARCHER) for i in range(5)]
    found = watch.bands(
        east + [alone, other] + archers, {10: (0.1, 0.0), 11: (0.1, 0.0), 40: (0.0, 0.1)}
    )
    assert [(band["owner"], band["units"]) for band in found] == [
        (4, [40, 41, 42, 43, 44]),
        (4, [10, 11, 12]),
        (3, [30]),
        (4, [20]),
    ]
    assert found[0]["kinds"] == {ARCHER: 5} and found[1]["kinds"] == {SWORDSMAN: 3}
    assert found[1]["centre"] == (308.0, 100.0) and found[1]["tiles"][12] == (316, 100)
    # she knows the move of two of the three: their mean is the band's; of one in five: nothing
    assert found[1]["move"] == (0.1, 0.0) and found[0]["move"] is None


def test_when_something_that_goes_on_as_it_goes_is_near_a_point_and_how_near_its_course_leads():
    west = (-0.1, 0.0)  # a tile in ten ticks, towards lower x
    # 100 tiles east of the point, heading straight for it: within 40 tiles after 60 tiles of way
    ticks, nearest = watch.approach((200, 100), west, (100, 100), 40)
    assert (round(ticks), round(nearest, 6)) == (600, 0.0)
    # its course passes 30 tiles beside the point: within 40 a little later, and never nearer than 30
    ticks, nearest = watch.approach((200, 130), west, (100, 100), 40)
    assert round(nearest, 6) == 30.0 and round(ticks) == round((100 - (40**2 - 30**2) ** 0.5) / 0.1)
    # 50 tiles beside it: it never comes within 40
    assert watch.approach((200, 150), west, (100, 100), 40) is None
    # heading away, and already beyond 40: never; already within 40: now
    assert watch.approach((200, 100), (0.1, 0.0), (100, 100), 40) is None
    assert watch.approach((120, 100), (0.1, 0.0), (100, 100), 40) == (0.0, 20.0)
    # one that stands, and one nothing is known of
    assert watch.approach((120, 100), (0.0, 0.0), (100, 100), 40) is None
    assert watch.approach((120, 100), None, (100, 100), 40) is None


def test_a_band_heads_for_the_castle_its_course_leads_nearest_to():
    keeps = {
        1: (73, 207),
        2: (131, 268),
        4: (322, 198),
    }  # source: measured 24.12.2026 on the map Green Haven
    band = {"centre": (322.0, 198.0), "move": None}
    assert watch.heads_for(band, keeps, 40) is None  # nothing known of its move
    # from the Snake's castle straight at the keep of place 2
    way = (131 - 322, 268 - 198)
    length = (way[0] ** 2 + way[1] ** 2) ** 0.5
    band["move"] = (0.05 * way[0] / length, 0.05 * way[1] / length)
    band["centre"] = (300.0, 206.0)
    name, ticks, nearest = watch.heads_for(band, {1: keeps[1], 2: keeps[2]}, 40)
    assert name == 2 and nearest < 1 and 2500 < ticks < 3000
    # a course between two castles: the one it passes nearer
    band["centre"], band["move"] = (300.0, 240.0), (-0.05, 0.0)
    assert watch.heads_for(band, {1: keeps[1], 2: keeps[2]}, 40)[0] == 2
    # a course that leads to neither
    band["move"] = (0.05, 0.0)
    assert watch.heads_for(band, {1: keeps[1], 2: keeps[2]}, 40) is None


def test_which_tiles_of_a_straight_way_an_enemy_shooter_reaches():
    shooters = [((150, 100), 20)]
    assert (
        watch.under_fire((150, 120), shooters) == 1 and watch.under_fire((150, 121), shooters) == 0
    )
    assert watch.under_fire((150, 126), shooters, margin=6) == 1
    # a way that passes 30 tiles beside him: no tile of it is reached, also with the margin
    assert watch.exposed((100, 130), (200, 130), shooters, margin=6) == (0, None, 0)
    # a way through his reach: the tiles 26 tiles before him to 26 behind (20 and the margin), the first after 24
    reached, first, most = watch.exposed((100, 100), (200, 100), shooters, margin=6)
    assert (reached, first, most) == (53, 24, 1)
    # two shooters who reach the same stretch are counted there
    assert watch.exposed((100, 100), (200, 100), shooters * 2, margin=6)[2] == 2
    # a way of no length is its one tile
    assert watch.exposed((150, 100), (150, 100), shooters) == (1, 0, 1)


@pytest.mark.parametrize("name", ["GROUP", "MEMORY", "FASTEST", "STANDS", "MARGIN"])
def test_the_numbers_of_her_watch_are_named(name):
    assert getattr(watch, name) > 0


# --- the seventh checker's findings (25.12.2026) ---


def test_the_course_of_one_man_on_a_straight_march_does_not_change_from_view_to_view():
    # U5: the list names whole tiles. Measured from one view to the next, 24 ticks apart, a man who needs 44 ticks for
    # a tile read "hers" at 22 of 100 views and another castle at 25
    places = {2: (100, 37), 1: (100, -60), 4: (-100, 0)}
    seen, read = watch.Watch(), []
    for tick in range(0, 3000, 24):
        walked = tick / 44
        length = (100**2 + 37**2) ** 0.5
        here = (int(100 * walked / length), int(37 * walked / length))
        moves = seen.look(tick, [unit(1, 4, here)])
        band = watch.bands([unit(1, 4, here)], moves)[0]
        goal = watch.heads_for(band, places, 40)
        read.append(goal and goal[0])
    settled = read[watch.LOOK_BACK // 24 + 1 :]
    assert settled and set(settled) == {2}


def test_a_move_is_measured_over_the_ticks_she_looks_back_and_a_turn_shows_within_them():
    seen = watch.Watch()
    for step in range(11):  # east, a tile in 20 ticks
        moves = seen.look(100 + 20 * step, [unit(1, 4, (50 + step, 80))])
    assert moves[1] == (0.05, 0.0) and len(seen.trail[(1, 4, SWORDSMAN)]) == 11
    for step in range(1, 11):  # then north
        moves = seen.look(300 + 20 * step, [unit(1, 4, (60, 80 - step))])
    assert moves[1] == (0.0, -0.05)
    # no more is kept than it takes to look back
    assert seen.trail[(1, 4, SWORDSMAN)][0][0] == 500 - watch.LOOK_BACK


def test_a_unit_that_has_stood_at_one_tile_for_longer_than_the_slowest_walker_stands():
    seen = watch.Watch()
    for step in range(5):
        seen.look(100 + 20 * step, [unit(1, 4, (50 + step, 80))])
    assert watch.walks(seen.moves[1])
    seen.look(180 + 80, [unit(1, 4, (54, 80))])
    assert watch.walks(seen.moves[1])  # 80 ticks at a tile: he may still be on his way to the next
    assert seen.look(180 + 100, [unit(1, 4, (54, 80))]) == {1: (0.0, 0.0)}


def halting(nr, at, goes, halts=True, kind=SWORDSMAN):
    """A unit of hers as situation.units_seen gives it."""
    return dict(unit(nr, 2, at, kind), goes=goes, halts=halts)


def test_who_stands_short_of_his_goal_for_longer_than_the_slowest_walker_is_stuck():
    seen, there = watch.Watch(), [halting(1, (50, 80), (60, 80)), unit(2, 4, (9, 9))]
    for tick in (100, 140, 180):
        seen.look(tick, there)
        assert seen.stuck == set()  # he may only just have been told to go
    seen.look(200, there)
    assert seen.stuck == {1}
    seen.look(200, there)
    assert seen.stuck == {1}, "the same list once more"
    seen.look(220, [halting(1, (50, 80), (60, 80), halts=False), there[1]])
    assert seen.stuck == set() and seen.halts == {}


@pytest.mark.parametrize(
    "then",
    [
        halting(1, (51, 80), (60, 80)),  # he has gone on a tile
        halting(1, (50, 80), (60, 81)),  # he has been told to go somewhere else
        halting(1, (50, 80), (60, 80), kind=ARCHER),  # somebody else has his slot
    ],
)
def test_whoever_has_gone_on_or_has_a_new_goal_has_only_just_stopped(then):
    seen = watch.Watch()
    seen.look(100, [halting(1, (50, 80), (60, 80))])
    seen.look(190, [then])
    seen.look(289, [then])
    assert seen.stuck == set()
    seen.look(290, [then])
    assert seen.stuck == {1}


def test_after_a_list_too_old_to_tell_nobody_is_stuck_yet():
    seen, there = watch.Watch(), [halting(1, (50, 80), (60, 80))]
    seen.look(100, there)
    seen.look(100 + watch.MEMORY + 1, there)
    assert seen.stuck == set()
    seen.look(100 + watch.MEMORY + 101, there)
    assert seen.stuck == {1}


def test_the_same_list_once_more_changes_nothing_of_what_she_knows():
    seen = watch.Watch()
    seen.look(100, [unit(1, 4, (50, 80))])
    seen.look(140, [unit(1, 4, (52, 80))])
    assert seen.look(140, [unit(1, 4, (52, 80))]) == {1: (0.05, 0.0)}
    assert seen.look(180, [unit(1, 4, (54, 80))]) == {1: (0.05, 0.0)}


def test_a_band_heads_for_the_castle_it_comes_into_first_not_for_one_it_passes_or_leaves():
    band = {"centre": (0, 0), "move": (0.05, 0.0)}
    # U3: her keep 16 tiles beside the course, her ally's straight on it but far behind: hers first
    assert watch.heads_for(band, {2: (90, 16), 1: (170, 0)}, 40)[0] == 2
    # passed at 35 tiles it is not the goal while the course leads into another one
    assert watch.heads_for(band, {2: (90, 35), 1: (170, 0)}, 40)[0] == 1
    # the course leads into none: the one it passes nearest
    assert watch.heads_for(band, {2: (90, 35), 1: (170, 30)}, 40)[0] == 1
    # a castle it walks away from is no goal, however near it still stands
    assert watch.heads_for(band, {3: (-10, 0), 1: (170, 0)}, 40)[0] == 1
    assert watch.heads_for(band, {3: (-10, 0)}, 40) is None


def test_how_far_a_point_lies_beside_a_way():
    assert watch.beside((5, 3), (0, 0), (10, 0)) == 3
    assert watch.beside((-4, 3), (0, 0), (10, 0)) == 5  # before its beginning: to the beginning
    assert watch.beside((13, 4), (0, 0), (10, 0)) == 5
    assert watch.beside((3, 4), (0, 0), (0, 0)) == 5
