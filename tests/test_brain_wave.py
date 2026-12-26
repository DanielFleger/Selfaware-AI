"""A wave of her assassins, played forward (ai/brain/wave.py). Without the game and without a map: the shooters are bits, the ways
lists of the shooters who see somebody on each step."""

import importlib.util
import math
from pathlib import Path

import pytest

PLACE = Path(__file__).resolve().parents[1] / "ai" / "brain" / "wave.py"
SPEC = importlib.util.spec_from_file_location("samurai_wave_under_test", PLACE)
wave = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(wave)

LIFE = 15000  # what one of her men has
GOLD = 60 / LIFE  # what a unit of it is worth
TAKES = 2.0  # what each of the shooters here takes off somebody in his line in a tick


def hits(who):
    return TAKES * bin(who).count("1")


def steps(blows):
    return blows  # a blow takes one step here


def harm(shooters, number):
    """What so many shooters take off her men in so many steps, by her reckoning."""
    return TAKES * shooters * number * wave.STEP * wave.FEAR


def offer(worth, blows, *sides):
    return wave.Offer(worth, blows, list(sides) or [([], 0)])


def planned(offers, men, health=None):
    return wave.plan(offers, men, health or men * LIFE, hits, steps, GOLD)


# --- the shooters, step by step ---


def test_a_shooter_who_sees_two_of_them_shoots_at_one():
    alone, both = wave.Fire(hits, [[1, 1]]), wave.Fire(hits, [[1, 1], [1, 1]])

    assert both.steps() == alone.steps() == [harm(1, 1)] * 2


def test_shooters_who_see_different_men_shoot_at_all_of_them():
    assert wave.Fire(hits, [[1], [2], [4]]).steps() == [harm(3, 1)]


def test_one_more_costs_only_what_new_shooters_take():
    fire = wave.Fire(hits, [[1, 1, 0]])

    assert fire.more([1, 1]) == 0
    assert fire.more([3, 1]) == harm(1, 1)
    assert fire.more([0, 0, 1]) == harm(1, 1)


def test_who_is_there_longer_than_the_others_is_alone_with_the_shooters():
    fire = wave.Fire(hits, [[1]])

    assert fire.more([1, 1, 1]) == harm(1, 2)
    fire.add([1, 1, 1])
    assert fire.marks == [1, 1, 1]


# --- what a man has before him ---


def test_all_of_them_arrive_at_the_same_step():
    near, far = offer(100, 2, ([8], 4)), offer(100, 2, ([1, 2, 3], 4))

    assert near.lines(1, 3, steps) == [[0, 0, 8, 4, 4, 8]]
    assert far.lines(1, 3, steps) == [[1, 2, 3, 4, 4, 3, 2, 1]]


@pytest.mark.parametrize("men, rounds", [(1, 5), (2, 3), (3, 2), (5, 1)])
def test_the_busiest_of_them_strikes_so_many_blows(men, rounds):
    assert offer(100, 5).rounds(men) == rounds


# --- the wave ---


def test_each_man_gets_a_house_of_his_own():
    offers = {nr: offer(100, 2, ([1], 1)) for nr in (1, 2, 3)}

    count, gain = planned(offers, 3)

    assert count == {1: 1, 2: 1, 3: 1}
    assert gain == pytest.approx(300, rel=0.1)


def test_with_fewer_men_than_houses_the_best_ones_are_taken():
    offers = {1: offer(50, 2), 2: offer(250, 2), 3: offer(110, 2)}

    assert planned(offers, 2)[0] == {2: 1, 3: 1}


def test_a_house_under_fire_is_left_out_when_it_costs_more_than_it_brings():
    many = 2**20 - 1  # twenty shooters
    offers = {1: offer(50, 5, ([many], many)), 2: offer(50, 5, ([0], 0))}

    count, gain = planned(offers, 4)

    assert count == {2: 1}
    assert gain == 50


def test_nothing_is_worth_it():
    many = 2**20 - 1

    assert planned({1: offer(50, 5, ([many], many))}, 1) == ({}, 0.0)
    assert planned({}, 5) == ({}, 0.0)


def test_what_one_house_does_not_pay_for_many_of_them_do_together():
    """The rule of the whole thing: the same shooters shoot at one man, whether one or eight of them are at work."""
    many = 2**20 - 1
    house = offer(70, 2, ([many], many))
    cost = GOLD * harm(20, 1 + 2 + 1)
    assert cost > 70  # for a single one it does not pay

    assert planned({1: house}, 8)[0] == {}
    count, gain = planned(dict.fromkeys(range(8), house), 8)

    assert count == dict.fromkeys(range(8), 1)
    assert gain > 0


def test_who_has_the_shorter_way_waits_so_that_all_of_them_are_at_work_at_once():
    many = 2**20 - 1
    near, far = offer(70, 2, ([0], many)), offer(70, 2, ([0] * 6, many))

    count, gain = planned({nr: far if nr % 2 else near for nr in range(8)}, 8)

    assert count == dict.fromkeys(range(8), 1)
    assert gain == pytest.approx(planned(dict.fromkeys(range(8), near), 8)[1])


def test_men_who_are_left_help_where_it_takes_longest():
    """As long as somebody is at work all of them are shot at: two men at the house that stands longest shorten it."""
    few = 2**6 - 1
    sides = [([few], few)] * 4
    offers = {1: offer(100, 2, *sides), 2: offer(300, 8, *sides)}

    count, _ = planned(offers, 4)

    assert count[1] == 1
    assert count[2] >= 2


def test_nobody_helps_where_nobody_shoots():
    offers = {1: offer(100, 2, ([0], 0), ([0], 0)), 2: offer(300, 8, ([0], 0), ([0], 0))}

    assert planned(offers, 10)[0] == {1: 1, 2: 1}


def test_a_second_man_comes_only_for_two_blows_and_to_a_side_of_his_own():
    wide, small, narrow = ([1], 1), offer(200, 3, *[([1], 1)] * 4), offer(200, 8, ([1], 1))

    assert planned({1: offer(200, 8, *[wide] * 4)}, 4)[0] == {1: 4}
    assert planned({1: small}, 4)[0] == {1: 1}
    assert planned({1: narrow}, 4)[0] == {1: 1}


def test_a_house_counts_as_surely_as_her_men_live_until_it_falls():
    many = 2**10 - 1
    house = {1: offer(1000, 2, ([many], many))}
    strong = wave.played(house, {1: 1}, 1, steps, hits, 100 * LIFE, GOLD)
    weak = wave.played(house, {1: 1}, 1, steps, hits, harm(10, 3) * 2, GOLD)

    lost = GOLD * harm(10, 4)
    assert strong == pytest.approx(1000 - lost, rel=0.02)
    # the house falls after three of the four steps, and three of eight parts of the health are gone by the end of the third
    assert weak == pytest.approx(1000 * (1 - 3 / 6) - lost, rel=0.02)


def test_dead_men_lose_no_more():
    many = 2**20 - 1
    house = {1: offer(1000, 50, ([many], many))}

    assert wave.played(house, {1: 1}, 1, steps, hits, LIFE, GOLD) == pytest.approx(-60)


def test_no_more_men_go_than_there_are():
    offers = {nr: offer(100, 2) for nr in range(9)}

    assert sum(planned(offers, 4)[0].values()) == 4


def test_a_house_nobody_gets_to_is_no_offer():
    assert planned({1: wave.Offer(500, 1, [])}, 3) == ({}, 0.0)


def test_the_reckoning_takes_no_longer_with_a_whole_castle():
    """Forty men and forty houses under the eyes of thirty shooters: the plan is there, and nobody is counted twice."""
    offers = {
        nr: offer(60 + nr, 2 + nr % 5, *[([2**30 - 1] * 6, 2 ** (nr % 30))] * 4) for nr in range(40)
    }

    count, gain = planned(offers, 40)

    assert sum(count.values()) <= 40
    assert gain > 0
    assert math.isfinite(gain)
