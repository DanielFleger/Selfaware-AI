"""Whom an enemy's shooters pick and what they take off them (ai/brain/volley.py): the game's own choice, with what was measured for it."""

import pytest
from open_ground import load

volley = load("volley")
ARCHER, CROSSBOWMAN, SLINGER = 22, 23, 72


def archers(number, far=10, first=0):
    return {nr: (ARCHER, far) for nr in range(first, first + number)}


def test_the_nearer_the_better_he_hits_and_from_too_far_not_at_all():
    for kind, reach in ((ARCHER, 54), (SLINGER, 22)):
        takes = [volley.rate(kind, far) for far in (reach, reach + 1)]
        assert takes[0] > 0 == takes[1]
    takes = [volley.rate(ARCHER, far) for far in (5, 12, 18, 25, 33, 40, 50)]
    assert takes == sorted(set(takes), reverse=True)
    assert volley.rate(ARCHER, 8) == 8.98 and volley.rate(ARCHER, 8.1) == 8.21


def test_who_was_not_measured_hits_so_many_times_as_hard_as_an_archer():
    for kind, times in volley.HARDER.items():
        assert volley.rate(kind, 5) == pytest.approx(times * 8.98)


def test_each_shoots_at_another_one_as_long_as_there_are_enough():
    one = volley.rate(ARCHER, 10)
    assert volley.alone(archers(4), 4) == volley.alone(archers(4), 40) == pytest.approx(4 * one)
    # two at each of them: each of the four takes 2 ** -0.4 of that
    assert volley.alone(archers(4), 2) == pytest.approx(4 * one * 2**-0.4)
    assert volley.alone({}, 5) == volley.alone(archers(3), 0) == 0


def test_two_groups_as_near_share_the_shooters():
    """Whoever nobody aims at yet comes first."""
    one = volley.rate(ARCHER, 10)
    here = archers(6)
    assert volley.shared([(here, 6)]) == [pytest.approx(6 * one)]
    assert volley.shared([(here, 3), (here, 3)]) == [pytest.approx(3 * one)] * 2


def test_who_is_nearer_gets_it_and_whom_nobody_aims_at_up_to_half_as_much_again():
    near, far = 10, 14
    # one near him, one farther: 5 x 80 + 200 = 600 against 5 x 112 + 200 = 760, that is within half as much again
    groups = [(archers(2, near), 1), (archers(2, far), 1)]
    took = [pytest.approx(volley.rate(ARCHER, tiles)) for tiles in (near, far)]
    assert volley.shared(groups) == took
    # at the near one the second shooter has 600 + 250 = 850, and 5 x 8 x 27 + 200 = 1280 is more than half as much again
    assert volley.shared([groups[0], (archers(2, 26), 1)])[1] > 0
    took = volley.shared([groups[0], (archers(2, 27), 1)])
    assert took == [pytest.approx(2 * volley.rate(ARCHER, near) * 2**-0.4), 0.0]


def test_when_somebody_aims_at_each_of_them_the_nearest_gets_the_next_one():
    # three shooters, one man in each group: the third has 600 + 250 against 760 + 250
    took = volley.shared([(archers(3, 10), 1), (archers(3, 14), 1)])
    twice = 2 * volley.rate(ARCHER, 10) * 2**-0.4
    assert took == [pytest.approx(twice), pytest.approx(volley.rate(ARCHER, 14))]


def test_who_sees_only_one_of_two_groups_shoots_at_that_one():
    one = pytest.approx(volley.rate(ARCHER, 10))
    assert volley.shared([(archers(1), 5), (archers(1, first=7), 5)]) == [one, one]
    assert volley.shared([({}, 5), (archers(1), 0)]) == [0.0, 0.0]


def test_it_makes_no_difference_in_which_order_the_shooters_are_named():
    here = archers(5, 9) | {40: (SLINGER, 12), 41: (CROSSBOWMAN, 30)}
    other = dict(sorted(here.items(), reverse=True))
    groups = [(here, 2), (archers(7, 16), 3)]
    assert volley.shared(groups) == volley.shared([(other, 2), groups[1]])


def test_whom_nobody_aims_at_is_the_nearest_of_those_wherever_he_is_named():
    near, far, farther = ((archers(2, tiles), 1) for tiles in (10, 20, 24))
    one = {tiles: pytest.approx(volley.rate(ARCHER, tiles)) for tiles in (10, 20)}
    # the second shooter has 850 at the near one, 1000 at the far one, whom nobody aims at, and 1160 at the farthest
    assert volley.shared([farther, far, near]) == [0.0, one[20], one[10]]
    assert volley.shared([far, near]) == [one[20], one[10]]
