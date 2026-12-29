"""Men who go together (ai/brain/march.py): from station to station to the tile where they wait for each other, and from which
tile of his way a man is told to work at a house. Without the game and without a map: tiles are enough here."""

import importlib.util
from pathlib import Path

import pytest

BRAIN = Path(__file__).resolve().parent.parent / "ai" / "brain"


def load(name):
    spec = importlib.util.spec_from_file_location("samurai_" + name, BRAIN / (name + ".py"))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


march = load("march")
House = load("raid").House
GRANARY, HOVEL = 19, 1
NEAR, WAITS, PACE = 5, 800, 10
ROUTE = [(120, 200), (140, 200), (160, 200)]


def squad(men, route=ROUTE, tick=1000, far=60):
    return march.March(men, route, tick, far)


def told(one, at):
    return one.stations(at, list(at), NEAR)


def test_how_far_two_tiles_are_apart_is_counted_in_steps():
    # a step leads to one of the eight tiles around, so the greater of the two distances counts
    assert march.apart((10, 20), (13, 27)) == 7 and march.apart((13, 27), (3, 20)) == 10


def test_where_one_stands_who_has_come_to_a_house():
    hovel = House(1, 4, HOVEL, (10, 20))  # its tiles: 10 to 13 and 20 to 23
    for here, tile in (((0, 0), (9, 19)), ((30, 22), (14, 22)), ((12, 40), (12, 24))):
        assert march.beside(here, hovel) == tile


@pytest.mark.parametrize(
    ("here", "idle", "works_now"),
    [
        ((241, 216), False, True),
        ((240, 216), False, True),
        ((239, 216), False, True),  # two tiles off, and from there the game chooses the same side
        ((238, 212), False, False),  # from there it would be the corner in the north
        ((239, 213), True, False),
        ((239, 214), False, False),
        ((239, 214), True, True),  # who stands idle two tiles off has come as near as he will
        ((239, 216), True, True),
        ((230, 216), False, False),
    ],
)
def test_he_works_at_a_house_from_the_tile_that_was_chosen_for_him(here, idle, works_now):
    """The game takes the tile beside the house that is nearest to him: he goes to his own first."""
    his, tile = House(1, 4, GRANARY, (242, 214)), (241, 216)
    assert march.comes_to(here, [tile], his, idle, 6) is works_now
    # as long as a station is left on his way he goes there, and on from it
    assert not march.comes_to(here, [(236, 216), tile], his, idle, 6)
    assert not march.comes_to(here, [here, tile], his, idle, 6)


@pytest.mark.parametrize(
    ("here", "works_now"),
    [
        (
            (253, 254),
            False,
        ),  # 29.12.2026, tick 2204: the game led him to (255, 257), in sight of six archers
        ((254, 255), False),
        ((255, 256), False),  # the corner: one tile from his own, and one from the other side
        ((255, 257), False),
        ((256, 254), True),  # straight before his side
        ((257, 256), True),  # one tile along it
        ((256, 256), True),
    ],
)
def test_around_the_corner_of_his_side_he_goes_on_to_his_own_tile_first(here, works_now):
    armoury, hidden = House(67, 3, GRANARY, (256, 257)), (256, 256)
    assert march.comes_to(here, [hidden], armoury, False, 4) is works_now


def test_each_of_them_goes_from_station_to_station_and_nobody_turns_round():
    one = squad([1, 2, 3])
    assert told(one, {1: (100, 200), 2: (110, 200), 3: (114, 200)}) == {(120, 200): [1, 2, 3]}
    # who is near his station hears the next one already
    found = told(one, {1: (101, 200), 2: (115, 200), 3: (118, 200)})
    assert found == {(120, 200): [1], (140, 200): [2, 3]}
    # and nobody goes back to one he has passed; at the last one he stays
    found = told(one, {1: (102, 200), 2: (110, 200), 3: (138, 200)})
    assert found == {(120, 200): [1], (140, 200): [2], (160, 200): [3]}
    assert told(one, {3: (160, 200)}) == {(160, 200): [3]}


def test_who_leads_them_says_which_station_a_man_hears_of_when_he_gets_a_new_one_or_will_be_at_his():
    route = [(120 + 20 * n, 200) for n in range(5)]
    one, asked, leads_to = squad([1], route), [], {}

    def leads(here, at):
        asked.append((here, at))
        return leads_to.get(at, at)

    def look(x, soon=0):
        asked.clear()
        ((tile, _men),) = one.stations({1: (x, 200)}, [1], NEAR, leads, soon).items()
        return tile[0], asked[:]

    # at his first look; then he is on his way
    assert look(100) == (120, [((100, 200), 0)]) and look(105) == (120, [])
    # before he stands there
    assert look(110, soon=9) == (120, []) and look(110, soon=10) == (120, [((110, 200), 0)])
    # who is near it hears of the next one, and of the last one the game leads him to from there
    leads_to[1] = 3
    assert look(115) == (180, [((115, 200), 1)]) and look(118) == (180, [])
    # at the last one there is nothing to ask
    leads_to[3] = 4
    assert look(171, soon=9) == (200, [((171, 200), 3)])
    assert look(195, soon=30) == (200, []) and look(200, soon=30) == (200, [])


def test_they_begin_when_most_of_them_are_there():
    men, there, far = list(range(10)), (158, 203), (120, 200)
    enough = round(march.TOGETHER * len(men))

    def begins(number):
        at = {nr: there if nr < number else far for nr in men}
        return squad(men).gathered(at, 1100, men, NEAR, WAITS, PACE)

    assert enough == 8 and begins(enough) and not begins(enough - 1)
    # who has fallen on the way is not waited for
    one = squad(men)
    one.units = men[:4]
    assert one.gathered(dict.fromkeys(men[:4], there), 1100, men[:4], NEAR, WAITS, PACE)


def test_the_others_are_waited_for_and_then_they_begin_without_them():
    one, at = squad([1, 2, 3]), {1: (160, 200), 2: (120, 200), 3: (120, 200)}
    for tick, begins in ((1100, False), (1099 + WAITS, False), (1100 + WAITS, True)):
        assert one.gathered(at, tick, list(at), NEAR, WAITS, PACE) is begins


def test_when_no_way_leads_there_they_begin_all_the_same():
    # nobody of them ever comes there: twice the time of the way, and then as long as one waits for the others
    one, at = squad([1, 2]), {1: (120, 200), 2: (120, 200)}
    late = 1000 + 2 * 60 * PACE + WAITS
    for tick, begins in ((late - 1, False), (late, True)):
        assert one.gathered(at, tick, list(at), NEAR, WAITS, PACE) is begins
