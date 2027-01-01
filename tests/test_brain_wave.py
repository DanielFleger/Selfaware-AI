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
TAKES = 4.0  # what each of the shooters here takes in a tick off a man nobody else aims at


def hits(who, men=1):
    """As cover.Scene.fire has it: where there are more shooters than men some aim at the same one, and take less each."""
    shooters = bin(who).count("1")
    return TAKES * shooters * max(1.0, shooters / men) ** -0.4


def steps(blows):
    return blows  # a blow takes one step here


def harm(shooters, number, men=1):
    """What so many shooters take in so many steps off so many men, by her reckoning."""
    return hits(2**shooters - 1, men) * number * wave.STEP


def offer(worth, blows, *sides, far=None):
    return wave.Offer(worth, blows, list(sides) or [([], 0)], far)


def planned(offers, men, health=None):
    """(the wave: {house: men}, what it brings)."""
    return wave.plan(offers, men, health or men * LIFE, hits, steps, GOLD)[:2]


def test_where_some_have_fallen_more_of_them_go_together_or_nobody():
    sides = [([], 0)] * 5
    for few, men, count in ((1, 8, {1: 1}), (3, 8, {1: 3}), (3, 2, {}), (6, 8, {})):
        house = wave.Offer(100, 2, sides, few=few)
        assert planned({1: house}, men)[0] == count, (few, men)
        both = {1: house, 2: offer(50, 2)}
        assert planned(both, men)[0].get(1, 0) == count.get(1, 0), "nor when there is another one"
    assert wave.Offer(100, 2, sides, same=40, few=3).after(40).few == 3


# --- the shooters, step by step ---


def test_a_shooter_who_sees_two_of_them_shoots_at_one():
    alone, both = wave.Fire(hits, [[1, 1]]), wave.Fire(hits, [[1, 1], [1, 1]])

    assert both.steps() == alone.steps() == [harm(1, 1)] * 2


def test_shooters_who_see_different_men_shoot_at_all_of_them():
    assert wave.Fire(hits, [[1], [2], [4]]).steps() == [harm(3, 1, men=3)] == [3 * harm(1, 1)]


def test_more_shooters_than_men_take_less_each_and_with_every_man_more():
    one, two, four = (wave.Fire(hits, [[15]] * men).steps()[0] for men in (1, 2, 4))

    assert harm(1, 1) < one < two < four == 4 * harm(1, 1)
    # who sees that many of them is hit by one more, too
    fire = wave.Fire(hits, [[15]])
    assert fire.more([15]) == pytest.approx(two - one)
    # a step on which nobody sees the others counts them not
    assert wave.Fire(hits, [[15], [0]]).steps() == [one]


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
    offers = {1: offer(30, 5, ([many], many)), 2: offer(50, 5, ([0], 0))}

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
    house = offer(45, 6, ([many], many))
    cost = GOLD * harm(20, 1 + 6 + 1)
    assert cost > 45  # for a single one it does not pay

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


def test_where_nobody_shoots_they_help_as_far_as_that_saves_time():
    offers = {1: offer(100, 2, ([0], 0), ([0], 0)), 2: offer(300, 8, ([0], 0), ([0], 0))}

    # the second man at the big house halves the time all of it takes; two blows are nothing to help with
    assert planned(offers, 10)[0] == {1: 1, 2: 2}


# --- what it brings for the time it takes ---


def test_how_long_a_wave_takes():
    one, two = (
        offer(100, 2, ([1, 1], 1), far=[640]),
        offer(100, 5, ([1], 1), ([1], 1), far=[0, 320]),
    )
    alone = wave.lasts({1: one}, {1: 1}, steps)

    assert alone == 640 + (2 + 2) * wave.STEP + wave.AFTER
    # the longest way there, the longest way in and the longest work
    assert wave.lasts({1: one, 2: two}, {1: 1, 2: 1}, steps) == alone + 3 * wave.STEP
    assert wave.lasts({2: two}, {2: 1}, steps) == (1 + 5) * wave.STEP + wave.AFTER
    assert wave.lasts({2: two}, {2: 2}, steps) == 320 + (1 + 3) * wave.STEP + wave.AFTER


def test_what_lies_far_off_is_left_for_the_next_wave():
    near = {nr: offer(100, 2, far=[100]) for nr in (1, 2, 3)}
    far = {nr: offer(100, 2, far=[4000]) for nr in (4, 5)}

    assert planned(near | far, 5)[0] == {1: 1, 2: 1, 3: 1}
    # and when nothing else is left they go there
    assert planned(far, 5)[0] == {4: 1, 5: 1}


def test_a_wave_says_what_it_costs_and_how_long_it_takes():
    house = {1: offer(1000, 2, ([1], 1), far=[200])}
    count, gain, lost, ticks = wave.plan(house, 1, LIFE, hits, steps, GOLD)

    assert count == {1: 1} and ticks == wave.lasts(house, count, steps)
    assert (gain, lost) == wave.played(house, count, 1, steps, hits, LIFE, GOLD)
    assert lost == pytest.approx(harm(1, 4))


def test_a_second_man_comes_only_for_two_blows_and_to_a_side_of_his_own():
    wide, small, narrow = ([1], 1), offer(200, 3, *[([1], 1)] * 4), offer(200, 8, ([1], 1))

    assert planned({1: offer(200, 8, *[wide] * 4)}, 4)[0] == {1: 4}
    assert planned({1: small}, 4)[0] == {1: 1}
    assert planned({1: narrow}, 4)[0] == {1: 1}


def test_a_house_counts_as_surely_as_her_men_live_until_it_falls():
    many = 2**10 - 1
    house = {1: offer(1000, 2, ([many], many))}
    strong, _ = wave.played(house, {1: 1}, 1, steps, hits, 100 * LIFE, GOLD)
    weak, _ = wave.played(house, {1: 1}, 1, steps, hits, harm(10, 3) * 2, GOLD)

    lost = GOLD * harm(10, 4)
    assert strong == pytest.approx(1000 - lost, rel=0.02)
    # the house falls after three of the four steps, and three of eight parts of the health are gone by the end of the third
    assert weak == pytest.approx(1000 * (1 - 3 / 6) - lost, rel=0.02)


def test_waiting_or_safe_men_do_not_keep_a_lone_attacker_alive():
    exposed = ([], 1)
    post = offer(1000, 4, exposed)
    lethal = LIFE / (4 * wave.STEP)  # source: synthetic fatal fourth step

    def choose(offers, n):
        return wave.plan(offers, n, n * LIFE, lambda *_: lethal, steps, GOLD)

    assert choose({1: post}, 27)[0] == {}
    assert choose({1: post, 2: offer(100, 4)}, 27)[0] == {2: 1}
    # Same fire even with two. The second man adds more by saving the prize than by saving arrows.
    wide = offer(1000, 4, exposed, exposed)
    assert choose({1: wide, 2: offer(200, 4)}, 2)[0] == {1: 2}


def test_dead_men_lose_no_more():
    many = 2**20 - 1
    house = {1: offer(1000, 50, ([many], many))}

    assert wave.played(house, {1: 1}, 1, steps, hits, LIFE, GOLD) == (pytest.approx(-60), LIFE)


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


def test_a_second_man_also_improves_the_chance_of_finishing():
    """One shooter sees who is at work at the first house: a second man there halves the time under his arrows."""
    under = harm(1, 10) * GOLD
    # Saving half the fire alone would lose to 0.8. The higher chance of finishing pays too.
    for worth, count in ((0.8 * under, {1: 2}), (8 * under, {1: 1, 2: 1})):
        offers = {1: offer(500, 10, ([], 1), ([], 1)), 2: offer(worth, 10)}
        assert planned(offers, 2)[0] == count


def test_what_two_houses_have_in_common_counts_once_when_the_next_one_is_chosen():
    """The market keeps the same soldiers from coming as the barracks do: with these on the list it brings little more, and what has
    nothing in common with them comes first."""
    offers = {
        1: wave.Offer(200, 1, [([], 0)], same=150),
        2: wave.Offer(190, 1, [([], 0)], same=150),
        3: wave.Offer(100, 1, [([], 0)]),
        4: wave.Offer(60, 1, [([], 0)]),
    }
    waves = [set(count) for count, _ in wave._waves(offers, 4, 4.0, hits, steps, 1.0, 2)]
    assert waves == [{1}, {1, 3}, {1, 3, 4}, {1, 2, 3, 4}]
    brought = [brings for _, (brings, _lost) in wave._waves(offers, 4, 4.0, hits, steps, 1.0, 2)]
    assert brought == [200, 300, 360, 400]


def test_what_is_gone_already_is_taken_off_what_a_house_has_in_common_with_others():
    market = wave.Offer(150, 3, [([], 0)], far=[64], same=100)
    for gone, worth, same in ((0, 150, 100), (30, 120, 70), (100, 50, 0), (400, 50, 0)):
        left = market.after(gone)
        assert (left.worth, left.same) == (worth, same), gone
        assert (left.blows, left.sides, left.far) == (3, market.sides, [64])


def test_who_goes_where_a_shooter_has_somebody_already_goes_there_for_nothing():
    under = harm(1, 1) * GOLD
    offers = {
        1: offer(500, 1, ([], 1)),
        2: offer(0.9 * under, 1, ([], 1)),  # the same shooter
        3: offer(0.5 * under, 1),  # and nobody at all
    }
    assert planned(offers, 2)[0] == {1: 1, 2: 1}
