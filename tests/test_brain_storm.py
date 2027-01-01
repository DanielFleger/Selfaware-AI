"""A storm at an enemy's lord played forward (ai/brain/storm.py): what brings him down and what it costs. The numbers are the
game's own (ai/catalog/fight.json) and those measured for his shooters (volley.py); ways, shooters and fighters are made by hand."""

import math

import pytest
from open_ground import load

storm, battle = load("storm"), load("battle")
volley = storm.volley
TABLE = battle.numbers()
ASSASSIN, LORD, SPEARMAN, SLAVE, ARCHER = 73, 55, 24, 71, 22
FULL, HIS = TABLE["health"][ASSASSIN], TABLE["health"][LORD]
STRUCK, TAKES = TABLE["melee"][ASSASSIN][LORD], TABLE["melee"][LORD][ASSASSIN]
SWORDSMAN = 75
STRUCK_AT_SWORDSMAN = TABLE["melee"][ASSASSIN][SWORDSMAN] * storm.STEP


FAR = 20
ONE = volley.rate(ARCHER, FAR)  # what an archer 20 tiles away takes off a man in a tick


def archers(number, far=FAR):
    return {nr: (ARCHER, far) for nr in range(number)}


def at_him(shooters=(0,) * 11, comes=(), fire=1.0, goal=None, **more):
    """The way in is ten tiles long; so many archers see each of its tiles from 20 tiles away, and nobody stands there but his
    lord."""
    sees = [archers(number) for number in shooters]
    shows = more.pop("shows", [True] * len(sees))
    return storm.Storm(sees, shows, list(comes), TABLE, ASSASSIN, LORD, fire, goal, **more)


def test_beside_him_all_of_them_strike_and_he_strikes_one():
    """He takes a man in full health in 100 ticks, and meanwhile all the others strike at him: six of them bring him down, five
    do not."""
    assert FULL / TAKES == 100
    castle = at_him()
    # the men who are left strike on: 5, 4, 3, 2 and 1 of them for 100 ticks each are too few for him
    assert 15 * 100 * STRUCK < HIS < 21 * 100 * STRUCK
    assert castle.needed() == 6 and castle.falls(6) and not castle.falls(5)


def test_who_runs_is_there_sooner_and_loses_less_on_the_way():
    """The same castle, with two archers at every tile of the way: only the ticks for a tile are others."""
    walks, runs = (at_him([0, *[2] * 10], step=step) for step in (16, 12.4))
    told = [castle.played(castle.fresh(12)) for castle in (walks, runs)]
    assert [left for left, _, _ in told] == [0.0, 0.0]
    assert told[0][1] - told[1][1] == pytest.approx(10 * (16 - 12.4), abs=2 * 16)
    assert told[1][2] < told[0][2]
    # beside the lord a blow takes as long as before: whoever stands there brings him down in the same time
    there = [castle.played([(10, FULL)] * 12)[1] for castle in (walks, runs)]
    assert there[0] == pytest.approx(there[1], abs=16)


def test_who_comes_at_men_who_run_reaches_them_farther_in():
    way = [(at, 0) for at in range(40)]
    foes = {1: ((26, 0), SPEARMAN)}  # he sees them from twelve tiles away
    steps = [storm.comes_at(way, (60, 0), foes, pace)[0][0] for pace in (storm.STEP, 12.4)]
    assert steps[0] < steps[1]


def test_a_few_are_lost_for_nothing_and_many_lose_little():
    castle = at_him([0, *[1] * 10])
    left, _, lost = castle.played(castle.fresh(5))
    assert left > 0 and lost == pytest.approx(5 * FULL)
    costs = [castle.played(castle.fresh(men))[2] for men in (12, 20, 40)]
    # but the first of them are there alone for a while, however many come behind
    assert costs == pytest.approx(sorted(costs, reverse=True)) and FULL < costs[-1] < 3 * FULL
    assert all(castle.falls(men) for men in (12, 20, 40))


def test_the_more_there_are_the_sooner_he_falls():
    castle = at_him()
    ticks = [castle.played(castle.fresh(men))[1] for men in (8, 16, 32)]
    assert ticks == sorted(ticks, reverse=True)
    # with every step the next ones of them are at him: after so many steps they have struck enough
    behind, struck, steps = [-at for at in castle.in_file([0] * 32)], 0, 0
    while struck < HIS:
        struck += sum(far <= steps for far in behind) * storm.STEP * STRUCK
        steps += 1
    assert ticks[-1] == pytest.approx((10 + steps) * storm.STEP, abs=storm.STEP)


def test_they_go_one_behind_the_other_until_they_are_with_him():
    castle = at_him()
    assert castle.in_file([0] * 5) == [0, -1, -2, -3, -4]
    # who has a tile of his own keeps it, and whoever is with him already stands beside the others there
    assert castle.in_file([4, 9, 2, 10, 10, 12, -7]) == [4, 9, 2, 10, 10, 10, -7]
    # who starts on or behind the tile of another one falls behind him, but on the last few tiles not by much yet
    assert castle.in_file([6, 6, 5, 5, 1]) == [6, 5, 5, 4, 1]
    # so many who set out from one tile get there one after the other: the last of nine eight steps after the first
    slow, fast = castle.played(castle.fresh(9)), castle.played([(9 - n, FULL) for n in range(9)])
    assert slow[1] - fast[1] == 9 * storm.STEP and slow[2] == fast[2]


def stack(men, tiles):
    """The game's own rule played tick by tick (setMoveDelayForUnitsOnSameTiles 0x0052F260, processUnitMove 0x00578C40, updateUnits): all
    of them start on one tile and go so many. How many tiles each comes later than one who walks alone, by number."""
    at, part, wait, last, done = ([0] * men for _ in range(5))
    tick = 0
    while not all(done):
        tick += 1
        for man in range(men):
            if done[man] or tick - last[man] < 2 + wait[man]:
                continue
            last[man], wait[man], part[man] = tick, max(0, wait[man] - 2), part[man] + 1
            if part[man] == 4:  # in the middle between two tiles he belongs to the next one
                at[man] += 1
                done[man] = tick if at[man] == tiles else 0
            part[man] %= 8
            here = [one for one in range(men) if at[one] == at[man] and not done[one]]
            for before, one in enumerate(here):
                if before and not wait[one]:
                    wait[one] = before // 2 + 1
    return [(ticks - done[0]) / 16 for ticks in done]


@pytest.mark.parametrize("tiles", [5, 10, 20])
def test_who_walks_behind_others_is_as_late_as_the_game_makes_him(tiles):
    told = stack(46, tiles)
    assert [storm.late(before, tiles) for before in (0, 2, 10, 22, 45)] == pytest.approx(
        [told[before] for before in (0, 2, 10, 22, 45)], abs=0.3
    )
    # between two columns of the table, too
    assert storm.late(37, tiles) == pytest.approx(told[37], abs=1.0)


def test_a_troop_gets_longer_as_it_walks_and_nobody_waits_for_those_behind_him():
    near, far = at_him([0] * 6).in_file([0] * 30), at_him([0] * 31).in_file([0] * 30)
    assert min(far) < 2 * min(near) < 0
    assert at_him([0] * 31).in_file([0] * 60)[:30] == far


def test_while_they_hang_at_a_wall_nobody_is_in_their_way():
    """Ten tiles to walk are ten tiles, however long they hang between them."""
    plain, walled = at_him([0] * 11), at_him([0] * 41, hangs=range(5, 35))
    assert plain.walks[0] == walled.walks[0] == 10
    assert plain.in_file([0] * 40) == walled.in_file([0] * 40)


def test_who_is_far_behind_makes_a_troop_of_his_own():
    """Twenty from one tile and twenty others from a tile far behind it: each half is as long as it would be alone. Those who are only
    a few tiles behind are one troop with the first ones."""
    castle, far = at_him(), 60
    alone = castle.in_file([0] * 20)
    assert castle.in_file([0] * 20 + [-far] * 20) == alone + castle.in_file([-far] * 20)
    near = castle.in_file([0] * 20 + [-2] * 20)
    # the second twenty are as late as if all forty had set out together
    assert near[:20] == alone and near[20:] == castle.in_file([0] * 40)[20:]


def test_a_troop_that_comes_in_two_halves_loses_more():
    """In the replay of the storms of 27.12.2026 every 100 ticks which half of them came later cost two men more."""
    castle = at_him([0, *[10] * 10], [(9, SWORDSMAN)] * 10)
    halves = ([(0, FULL)] * 20 + [(-late, FULL)] * 20 for late in (0, 6, 12, 25))
    lost = [castle.played(men)[2] / FULL for men in halves]
    assert lost == sorted(lost) and lost[-1] > 1.2 * lost[0]


def test_the_fire_costs_the_troop_the_same_from_as_many_men_as_shooters_on_and_fewer_of_them_less():
    seen = at_him([0, *[2] * 9, 0], goal=9 * HIS)  # two shooters, nine tiles, nobody at the end
    alone = at_him(goal=9 * HIS)
    for men in (20, 30, 40):
        strong = [(0, 100 * FULL)] * men  # nobody falls
        long = -min(seen.in_file([0] * men))
        costs = seen.played(strong)[2] - alone.played(strong)[2]
        # from when the first of them comes into their sight until the last one leaves it; one alone draws less
        assert 8 + long <= costs / (storm.STEP * 2 * ONE) <= 9 + long
    # both of them at one man: each takes 2 ** -0.4 of that. He has health for the way in
    rich = [(0, 100 * FULL)]
    costs = seen.played(rich)[2] - alone.played(rich)[2]
    assert costs == pytest.approx(9 * storm.STEP * 2 * ONE * 2**-0.4)


def test_of_three_men_on_a_tile_the_arrows_hit_the_first():
    # one archer, and health for four steps under his arrows: of six men the first two have to share them
    seen = at_him([1] * 11, goal=1e9)
    hurt = 4 * storm.STEP * ONE
    beside = storm.STEP * TAKES
    # after four steps one of three has fallen, and the other two have not been hit
    left = seen.played([(-40, hurt * 1e6), (0, hurt), (0, hurt), (0, hurt)], 1.0)
    assert left[2] >= 3 * hurt and beside > 0
    fell = at_him([1] * 11, goal=1.0).played([(6, hurt), (6, hurt), (6, hurt)])
    # one of them has fallen, no more: the one behind him has a tile to go still, and is hit on that
    assert fell == (0.0, 5 * storm.STEP, pytest.approx(hurt + storm.STEP * ONE))


def test_so_many_times_the_losses_and_so_many_times_the_shooters():
    under_fire = [0, *[25] * 10]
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
    his = at_him(hiding=8, where=3)
    seen = at_him(comes=[(3, ASSASSIN)] * 4)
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
    men = [(10, FULL)] * 20
    assert late.played(men)[1] == free.played(men)[1]
    assert late.played(men)[2] > free.played(men)[2]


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
    castle = at_him([2] * 11)
    ahead = castle.played([(0, FULL)])
    behind = castle.played([(-20, FULL)])
    assert behind[2] == ahead[2] and behind[1] == ahead[1] + 20 * storm.STEP


def test_a_flame_on_the_way_burns_each_of_them():
    flame = 100
    burns = [0] * 5 + [flame] + [0] * 5
    castle, longer, cool = (
        at_him(burns=burns),
        at_him(burns=burns, goal=9 * HIS),
        at_him(goal=9 * HIS),
    )
    for men in (12, 20):
        strong = [(0, 100 * FULL)] * men  # nobody falls, and all of them are through before he does
        more = longer.played(strong)[2] - cool.played(strong)[2]
        assert more == pytest.approx(men * flame * storm.STEP)
    # nobody burns before he is on the way, and with bad luck they burn as many times as she fears
    late = [(-3, 100 * FULL)] * 20
    assert longer.played(late)[2] - cool.played(late)[2] == pytest.approx(more)
    assert longer.played(strong, 0.5)[2] == pytest.approx(longer.played(strong)[2] / 2)
    # who turns back goes through it again
    assert castle.leaving([(7, FULL), (6, FULL), (3, FULL)]) == 2 * flame * storm.STEP
    # and where all burn nobody gets there
    assert not at_him(burns=[flame] * 11).falls(30)


def test_who_is_not_on_the_way_yet_burns_on_none_of_its_tiles():
    last = at_him(burns=[0] * 10 + [2 * FULL])  # whoever comes to him burns up there
    left, ticks, lost = last.played([(-3, FULL)])
    assert (left, lost) == (HIS - STRUCK * storm.STEP, FULL), "one blow at him, and he is gone"
    assert ticks == last.played([(0, FULL)])[1] + 3 * storm.STEP


def test_to_leave_costs_the_fire_on_the_way_back():
    castle = at_him([0, *[1] * 10])
    assert castle.leaving([(0, FULL)] * 3) == 0
    assert castle.leaving([(5, FULL), (0, FULL)]) == pytest.approx(5 * storm.STEP * ONE)
    assert castle.leaving([(10, 10.0)]) == 10.0, "nobody loses more than he has"
    assert castle.leaving([]) == 0


def test_when_even_the_most_do_not_bring_him_down_there_is_no_number():
    fortress = at_him([150] * 11)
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


def test_who_has_beaten_one_has_the_next_one_at_him_where_he_stands():
    """Two of them come at him on the fourth tile of the way: there he stands until he has beaten both of them, and he runs over the
    next one, the only one his shooters see."""
    seen = at_him([9 * (at == 5) for at in range(11)], comes=[(4, SPEARMAN)] * 2, goal=1.0)
    arrows = seen._fire((5 * storm.TILE + 1,))[0]
    blows = 2 * 8 * 20 * storm.STEP
    assert seen.played(seen.fresh(1)) == (
        0.0,
        (10 + 2 * 8) * storm.STEP,
        pytest.approx(arrows + blows),
    )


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
    seen = at_him([1] * 11, goal=1.0)
    first = (5, 3 * storm.STEP * ONE)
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
        made = storm.Storm([{}] * 11, [False] * 11, [(4, 999)], table, ASSASSIN, LORD)
        assert made.comes == []


def test_nobody_goes_with_a_man_who_has_fallen():
    assert at_him(goal=1000.0).played([(10, 0.0)]) == (1000.0, 0, 0.0)


# --- whom his shooters see ---


def test_nobody_shoots_where_nobody_sees_an_assassin():
    men = [(0, FULL)] * 8
    seen, hidden = at_him([4] * 11), at_him([4] * 11, shows=[False] * 11)
    assert (
        hidden.played(men) == at_him().played(men) and seen.played(men)[2] > hidden.played(men)[2]
    )
    assert hidden.leaving([(10, FULL)] * 3) == 0


def shot(castle, at, there=(), step=5):
    """([(at which tile his shooters see a group, how many they are to them)], who is hit) with these men on these tiles of the way
    {man: tile}, and others `there` with the lord."""
    walk = sorted(man - (tile - step) * storm.TILE for man, tile in at.items())
    hit = castle._shot([*there], walk, step, 1.0)
    return [divmod(one, storm.TILE) for groups in castle.fires for one in groups], [*hit]


def test_who_walks_close_to_each_other_is_one_group():
    last = 8 - storm.GROUP
    at = {0: 8, 1: last, 2: last - 1, 3: 1}
    # of three men on their way in one group the arrows hit the first
    assert shot(at_him([9] * 11), at) == ([(8, 2), (last - 1, 1), (1, 1)], [0, 2, 3])
    # with more men than shooters it is all the same how many they are: that keeps few cases to reckon
    assert shot(at_him([2] * 11), dict.fromkeys(range(4), 5)) == ([(5, 2)], [0, 1])
    assert shot(at_him([2] * 11), {}, there=range(4)) == ([(10, 2)], [0, 1])
    # who has not come to the way yet is in none
    assert shot(at_him([9] * 11), {1: -1, 2: 4}) == ([(4, 1)], [2])
    assert shot(at_him([9] * 11), {}) == ([], [])


def test_who_comes_up_to_the_lord_is_one_group_with_those_who_are_there():
    at = {2: 10 - storm.GROUP, 3: 9 - storm.GROUP}
    assert shot(at_him([9] * 11), at, there=[0, 1]) == ([(10, 3), (9 - storm.GROUP, 1)], [0, 3])
    # where nobody sees them beside the lord whoever is behind them stands for himself
    dark = at_him([9] * 11, shows=[*[True] * 10, False])
    assert shot(dark, at, there=[0, 1]) == ([(10 - storm.GROUP, 2)], [2])


def test_who_is_out_of_their_sight_is_in_no_group():
    def gap(hides=7):
        return at_him([9] * 11, shows=[at != hides for at in range(11)])

    assert shot(gap(), {0: 7, 1: 8, 2: 6, 3: 7}) == ([(8, 2)], [1])
    assert shot(gap(), {0: 7, 1: 6}) == ([(6, 1)], [1])
    last = 8 - storm.GROUP
    assert shot(gap(last), {0: 8, 1: last}) == ([(8, 1)], [0])


def test_two_groups_share_his_shooters():
    """One of them is at the lord, the other one six tiles behind: each has one of the two archers for himself."""
    goal = 1e9
    seen, alone = at_him([2] * 11, goal=goal), at_him([1] * 11, goal=goal)
    life = 4 * storm.STEP * (ONE + TAKES)
    # who is at the lord lives as long as with one archer
    apart = seen.played([(10, life), (-60, FULL)])[1], alone.played([(10, life), (-60, FULL)])[1]
    together = [castle.played([(10, life), (4, 1e6)], 1.0)[2] for castle in (seen, alone)]
    assert apart[0] == apart[1] and together[0] > together[1]


def test_what_the_shooters_take_changes_when_somebody_has_fallen():
    # two men at the lord and three archers: when one has fallen all three shoot at the other one
    castle = at_him([3] * 11, goal=1e9)
    weak = 3 * storm.STEP * TAKES
    left, ticks, lost = castle.played([(10, weak), (10, FULL)])
    two, one = (storm.STEP * (TAKES + volley.alone(archers(3), men)) for men in (2, 1))
    assert two > one and lost == pytest.approx(weak + FULL)
    assert ticks == storm.STEP * (storm.math.ceil(weak / two) + storm.math.ceil(FULL / one))


def test_who_has_won_goes_at_whom_he_reaches_first():
    castle = at_him()  # the lord stands beside step 10
    towards, after = storm.HIS_PACE / (storm.HIS_PACE + storm.STEP), storm.HIS_PACE / storm.STEP
    assert castle._to_them(5, [2]) == math.ceil(3 * towards), "they walk at each other"
    assert castle._to_them(5, [8]) == math.ceil(5 * after), "who has come past him is at the lord"
    assert castle._to_them(9, [10, 1]) == math.ceil(1 * after) < math.ceil(8 * towards)
    assert castle._to_them(5, [8, 4]) == math.ceil(1 * towards)


def test_who_is_at_blows_does_not_get_away():
    """His fighters who have come at them already make it dear to leave; those farther in than they have come do not count yet."""
    calm = [0] * 11
    alone, met = at_him(calm), at_him(calm, comes=[(4, SWORDSMAN), (5, SWORDSMAN), (9, SWORDSMAN)])
    men = [(6, FULL)] * 8
    one = met.comes[0][1] * met.comes[0][2]
    assert alone.leaving(men) == 0
    assert 0 < met.leaving(men) == pytest.approx(min(8 * FULL, 2 * one))
    assert met.leaving([(3, FULL)] * 8) == 0, "nobody has come at them so far out"
    assert met.leaving([(6, 10.0)]) == 10.0, "nobody loses more than he has"
    under_fire = at_him([1] * 11, comes=[(4, SWORDSMAN)])
    assert under_fire.leaving(men) > at_him([1] * 11).leaving(men) + one, (
        "and they shoot at who stands there"
    )


def test_the_fewer_turn_back_the_less_the_arrows_take():
    castle = at_him([5] * 11)
    two, five, ten = (castle.leaving([(10, FULL)] * men) for men in (2, 5, 10))
    assert two < five == ten


def test_where_she_begins_to_look_changes_only_how_many_storms_are_played():
    def look(guess, **more):
        castle = at_him([60] * 11)
        return castle.needed(guess=guess, **more), len(castle.known)

    number, played = look(0)
    assert number > 9 and played > 4
    assert look(number) == (number, 2), "one with so many, and one with a man less"
    for guess in (1, number - 4, number - 1, number + 1, 2 * number, 10 * storm.MOST):
        assert look(guess)[0] == number, guess
    # with fewer than `least` he does not fall, that is known: nobody asks. Nor with more than there can be
    assert look(1, least=number) == look(number, least=number) == (number, 1)
    assert look(number + 2, least=number) == (number, 3)
    assert look(number, most=number - 1) == (None, 1)
    assert look(number - 2, most=number) == (number, 3)


def test_no_more_men_are_asked_about_than_the_most_there_can_be():
    castle = at_him()
    assert castle.needed(most=6) == 6 and castle.needed(most=5) is None
