"""A storm at an enemy's lord played forward (ai/brain/storm.py): what brings him down and what it costs. The numbers are the
game's own (ai/catalog/fight.json); ways, shooters and fighters are made by hand."""

import pytest
from open_ground import load

storm, battle = load("storm"), load("battle")
TABLE = battle.numbers()
ASSASSIN, LORD, SPEARMAN, SLAVE = 73, 55, 24, 71
FULL, HIS = TABLE["health"][ASSASSIN], TABLE["health"][LORD]
STRUCK, TAKES = TABLE["melee"][ASSASSIN][LORD], TABLE["melee"][LORD][ASSASSIN]
SWORDSMAN = 75
STRUCK_AT_SWORDSMAN = TABLE["melee"][ASSASSIN][SWORDSMAN] * storm.STEP


def each(who):
    """Every shooter takes 2 of a man's health in a tick."""
    return 2.0 * bin(who).count("1")


def at_him(marks=(0,) * 11, comes=(), fire=1.0, goal=None):
    """The way in is ten tiles long; nobody shoots and nobody stands there but his lord."""
    return storm.Storm(list(marks), each, list(comes), TABLE, ASSASSIN, LORD, fire, goal)


def test_beside_him_all_of_them_strike_and_he_strikes_one():
    """He takes a man in full health in 100 ticks, and meanwhile all the others strike at him: six of them bring him down, five
    do not."""
    assert FULL / TAKES == 100
    castle = at_him()
    # the men who are left strike on: 5, 4, 3, 2 and 1 of them for 100 ticks each are too few for him
    assert 15 * 100 * STRUCK < HIS < 21 * 100 * STRUCK
    assert castle.needed() == 6 and castle.falls(6) and not castle.falls(5)


def test_a_few_are_lost_for_nothing_and_many_lose_hardly_anything():
    castle = at_him(marks=[0, *[0b111] * 10])
    left, _, lost = castle.played(castle.fresh(5))
    assert left > 0 and lost == pytest.approx(5 * FULL)
    costs = [castle.played(castle.fresh(men))[2] for men in (12, 20, 40)]
    assert costs == sorted(costs, reverse=True) and costs[-1] < 2 * FULL
    assert all(castle.falls(men) for men in (12, 20, 40))


def test_the_more_there_are_the_sooner_he_falls():
    castle = at_him()
    ticks = [castle.played(castle.fresh(men))[1] for men in (8, 16, 32)]
    way = 10 * storm.STEP
    assert ticks == sorted(ticks, reverse=True)
    assert ticks[-1] == pytest.approx(way + HIS / (32 * STRUCK), abs=2 * storm.STEP)


def test_the_fire_on_the_way_costs_the_troop_the_same_however_many_they_are():
    seen = at_him(marks=[0, *[0b11] * 9, 0])  # two shooters, nine tiles, nobody at the end
    alone = at_him()
    for men in (20, 30, 40):
        costs = seen.played(seen.fresh(men))[2] - alone.played(alone.fresh(men))[2]
        assert costs == pytest.approx(9 * storm.STEP * each(0b11))


def test_so_many_times_the_losses_and_so_many_times_the_shooters():
    under_fire = [0, *[(1 << 60) - 1] * 10]
    calm, worse = at_him(under_fire), at_him(under_fire, fire=3.0)
    assert calm.needed(1.0) < calm.needed(1.5) < calm.needed(2.5)
    assert calm.needed(1.0) < worse.needed(1.0)
    assert worse.played(worse.fresh(20))[2] > calm.played(calm.fresh(20))[2]


def test_each_of_his_fighters_holds_one_of_them_up():
    free, met = at_him(), at_him(comes=[(4, SPEARMAN)])
    assert met.played(met.fresh(1))[1] > free.played(free.fresh(1))[1], "he has to beat him first"
    assert met.played(met.fresh(8))[2] > free.played(free.fresh(8))[2]
    crowd = at_him(comes=[(4, SPEARMAN)] * 12)
    assert crowd.needed() > free.needed()


def test_who_may_hide_beside_him_comes_out_as_far_as_she_reckons_with_him():
    alone = at_him()
    his = storm.Storm(alone.marks, each, [], TABLE, ASSASSIN, LORD, hiding=8, where=3)
    seen = storm.Storm(alone.marks, each, [(3, ASSASSIN)] * 4, TABLE, ASSASSIN, LORD)
    assert his.played(his.fresh(20)) == alone.played(alone.fresh(20)), "nobody reckons with them"
    assert his.played(his.fresh(20), 1.5, 0.5) == seen.played(seen.fresh(20), 1.5)
    needs = [his.needed(share=share) for share in (0, 0.5, 1)]
    assert needs[0] == alone.needed() < needs[1] == seen.needed() < needs[2]


def test_a_fighter_who_finds_nobody_free_comes_at_the_next_one():
    """One man meets three of them: he beats one after the other, and that takes him longer with every one."""
    ticks = [at_him(comes=[(4, SPEARMAN)] * n) for n in range(4)]
    ticks = [castle.played(castle.fresh(1), 0.0)[1] for castle in ticks]
    assert ticks == sorted(set(ticks))


def test_who_stands_beside_him_strikes_on_whoever_strikes_at_him():
    # they are all at him when the spearman comes: it costs them health and no time
    late = at_him(comes=[(10, SPEARMAN)])
    free = at_him()
    assert late.played(late.fresh(20))[1] == free.played(free.fresh(20))[1]
    assert late.played(late.fresh(20))[2] > free.played(free.fresh(20))[2]


def test_a_storm_is_played_on_from_where_they_stand():
    castle = at_him()
    whole = castle.played(castle.fresh(12))
    # beside him already, and half of his health is gone
    wounded = at_him(goal=HIS / 2)
    left, ticks, lost = wounded.played([(10, FULL)] * 12)
    assert left == 0 and ticks < whole[1] / 2 and lost < whole[2]
    # hurt men bring less than fresh ones
    assert castle.played([(10, FULL / 10)] * 6)[0] > 0 == castle.played([(10, FULL)] * 6)[0]
    # nobody left: he keeps what he has
    assert at_him(goal=1000.0).played([]) == (1000.0, 0, 0.0)


def test_those_who_are_behind_come_later():
    castle = at_him()
    here, late = [(0, FULL)] * 6, [(-30, FULL)] * 6
    together = castle.played(here + [(0, FULL)] * 6)
    apart = castle.played(here + late)
    alone = castle.played(here)
    assert together[1] < apart[1] <= alone[1]


def test_nobody_shoots_at_one_who_has_not_come_to_the_way_yet():
    castle = at_him(marks=[0b11] * 11)
    ahead = castle.played([(0, FULL)])
    behind = castle.played([(-20, FULL)])
    assert behind[2] == ahead[2] and behind[1] == ahead[1] + 20 * storm.STEP


def test_to_leave_costs_the_fire_on_the_way_back():
    castle = at_him(marks=[0, *[0b1] * 10])
    assert castle.leaving([(0, FULL)] * 3) == 0
    assert castle.leaving([(5, FULL), (0, FULL)]) == pytest.approx(5 * storm.STEP * each(1))
    assert castle.leaving([(10, 10.0)]) == 10.0, "nobody loses more than he has"
    assert castle.leaving([]) == 0


def test_when_even_the_most_do_not_bring_him_down_there_is_no_number():
    fortress = at_him(marks=[(1 << 400) - 1] * 11)
    number = fortress.needed()
    assert fortress.falls(number) and not fortress.falls(number - 1)
    assert fortress.needed(most=number) == number and fortress.needed(most=number - 1) is None


def test_his_fighters_come_when_somebody_is_near():
    way, lord = [(x, 0) for x in range(40)], (40, 0)
    # one at his post beside the way, one beside his lord, one far from all of it
    foes = {1: ((10, 5), SPEARMAN), 2: ((41, 2), SPEARMAN), 3: ((10, 60), SPEARMAN)}
    found = storm.comes_at(way, lord, foes)
    assert len(found) == 2
    (first, _), (second, _) = found
    assert 0 <= first <= 10, (
        "he sees the first of them twelve tiles off, and they walk at each other"
    )
    out = 40 - storm.SORTIE
    assert out <= second <= out + storm.SORTIE, "he comes out when they are near his lord"


def test_who_can_not_fight_by_the_book_is_left_out():
    assert at_him(comes=[(3, 999)]).comes == []
    assert len(at_him(comes=[(3, SLAVE)]).comes) == 1


# --- who comes at them, and at whom ---


def test_his_men_come_out_when_somebody_is_near_and_both_walk_at_each_other():
    way, lord = [(x, 5) for x in range(41)], (41, 5)

    def met(*tile):
        found = storm.comes_at(way, lord, {1: (tile, SPEARMAN)})
        assert all(kind == SPEARMAN for _, kind in found)
        return [step for step, _ in found]

    def after(at, gap):  # he needs 25 ticks for a tile and they 16
        return [at + -(-gap * 25 // 41)]

    # who stands beside his lord comes when they are 17 tiles from the lord
    assert met(*lord) == after(24, 17)
    assert met(lord[0] + storm.BESIDE, 5) == after(24, 17 + storm.BESIDE)
    # anybody else when they are 12 tiles from him, whichever way he stands
    assert met(lord[0] + storm.BESIDE + 1, 5) == after(36, 12)
    assert met(20, 5 + storm.POST) == met(20, 5 - storm.POST) == after(8, 12)
    assert met(20, 5 + storm.POST + 1) == met(20, 5 - storm.POST - 1) == []
    # one after the other, whoever is named first
    both = storm.comes_at(way, lord, {1: (lord, SPEARMAN), 2: ((20, 5), SLAVE)})
    assert both == [(after(8, 12)[0], SLAVE), (after(24, 17)[0], SPEARMAN)]


def test_a_fight_costs_him_the_blows_until_the_other_one_has_fallen():
    # a spearman has 10000 and loses 80 a tick: 8 steps, and in each of them he takes 20 a tick off the man
    met = at_him(comes=[(4, SPEARMAN)], goal=1.0)
    assert met.played(met.fresh(1)) == (0.0, (10 + 8) * storm.STEP, 8 * 20 * storm.STEP)


def test_who_has_won_goes_after_the_others_with_what_is_left_of_him():
    # a man needs 16 steps to beat a swordsman, and he falls after 10: the next one has six of them left to do
    blow = TABLE["melee"][SWORDSMAN][ASSASSIN] * storm.STEP
    assert TABLE["health"][SWORDSMAN] / STRUCK_AT_SWORDSMAN == 15.625 and FULL / blow == 9.375
    met = at_him(comes=[(4, SWORDSMAN)], goal=1.0)
    # the second one is ten steps behind the first tile when he falls at the fourth: they walk at each other
    first, second = (4, FULL), (-20, FULL)
    left, ticks, lost = met.played([first, second])
    assert (left, ticks, lost) == (0, (20 + 6 + 10) * storm.STEP, FULL + 6 * blow)
    # and the third one finds nobody any more
    assert met.played([first, second, (-20, FULL)])[2] == lost


def test_who_has_won_needs_his_time_to_the_lord_when_they_have_come_past_him():
    blow = TABLE["melee"][SWORDSMAN][ASSASSIN] * storm.STEP
    comes, back = [(4, SWORDSMAN)], TAKES * storm.STEP

    def lost(blows):
        """Two of them, the first meets him six tiles before the lord; the second strikes so many blows until the lord falls."""
        met = at_him(comes=comes, goal=blows * STRUCK * storm.STEP)
        left, ticks, costs = met.played([(4, FULL), (3, 100 * FULL)])
        assert (left, ticks) == (0, (7 + blows - 1) * storm.STEP)
        return costs - FULL - (blows - 1) * back

    # the first one falls in ten steps, then he has six tiles to go: 10 steps more. The other one is at the lord from step 7 on
    there = 10 + storm.math.ceil(6 * storm.HIS_PACE / storm.STEP)
    assert lost(there - 7) == 0 and lost(there - 7 + 2) == blow and lost(there - 7 + 3) == 2 * blow


def test_whoever_strikes_at_the_lord_beats_nobody_who_strikes_at_him():
    # a spearman whom he does not look at has all the time he needs: he takes one after the other
    met = at_him(comes=[(10, SPEARMAN)], goal=1e9)
    step = storm.STEP * (TAKES + TABLE["melee"][SPEARMAN][ASSASSIN])
    left, ticks, lost = met.played([(10, 20 * step), (10, 5 * step)])
    alone = at_him(goal=1e9).played([(10, 20 * step), (10, 5 * step)])
    assert ticks == 25 * storm.STEP < alone[1] and lost == 25 * step


def test_whoever_is_beside_the_lord_can_have_two_of_them_at_him():
    # three steps of blows bring this lord down: two steps in which he and both of them strike
    met = at_him(comes=[(10, SPEARMAN)] * 2, goal=3 * STRUCK * storm.STEP)
    left, ticks, lost = met.played([(10, FULL)])
    assert (left, ticks) == (0, 2 * storm.STEP)
    assert lost == 2 * storm.STEP * (TAKES + 2 * TABLE["melee"][SPEARMAN][ASSASSIN])


def test_they_come_at_who_is_still_on_his_way_and_at_the_first_of_those():
    alone, met = (at_him(comes=comes, goal=1.0) for comes in ([], [(4, SPEARMAN)]))
    # the first one is held up for eight steps, and the second one walks past them
    assert alone.played([(2, FULL), (8, FULL)])[1] == 2 * storm.STEP
    assert met.played([(2, FULL), (8, FULL)])[1] == 8 * storm.STEP
    # they do not wait for those who are far behind
    assert met.played([(0, FULL), (-30, FULL)])[1] == (10 + 8) * storm.STEP
    # who strikes at the lord already is left alone as long as another one comes: he lives for just the ten blows it takes
    long = at_him(comes=[(0, SPEARMAN)], goal=10.0 * STRUCK * storm.STEP)
    assert long.played([(10, 10 * TAKES * storm.STEP), (0, FULL)])[1] == 9 * storm.STEP


def test_the_shooters_shoot_at_the_first_of_them():
    # he has health for three tiles: the second one is the first to get there
    seen = at_him(marks=[0b1] * 11, goal=1.0)
    first = (5, 3 * storm.STEP * each(0b1))
    assert at_him(goal=1.0).played([first, (0, FULL)])[1] == 5 * storm.STEP
    assert seen.played([first, (0, FULL)])[1] == 10 * storm.STEP


def test_a_kind_the_game_has_no_numbers_for_comes_at_nobody():
    health, melee = TABLE["health"], TABLE["melee"]
    his, hers = {ASSASSIN: 10}, dict(melee[ASSASSIN])
    for table in (
        TABLE,
        {"health": health | {999: 5000}, "melee": melee},
        {"health": health, "melee": melee | {999: his, ASSASSIN: hers | {999: 50}}},
        {
            "health": health | {999: 5000},
            "melee": melee | {999: his, ASSASSIN: hers | {999: 0}},
        },
    ):
        made = storm.Storm([0] * 11, each, [(4, 999)], table, ASSASSIN, LORD)
        assert made.comes == []


def test_nobody_goes_with_a_man_who_has_fallen():
    assert at_him(goal=1000.0).played([(10, 0.0)]) == (1000.0, 0, 0.0)
