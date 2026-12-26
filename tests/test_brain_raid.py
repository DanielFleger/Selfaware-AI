"""SamurAI's raids (ai/brain/raid.py): what a raid costs and brings, which houses a squad goes at, and how her slaves go
together, part close to it and go on to the next house when one burns. No game: the pictures are made by hand, the ways
to the houses are straight lines (ai/brain/roads.py)."""

import importlib.util
import math
from pathlib import Path

import pytest

BRAIN = Path(__file__).resolve().parent.parent / "ai" / "brain"


def load(name):
    spec = importlib.util.spec_from_file_location("samurai_" + name, BRAIN / (name + ".py"))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


raid, roads = load("raid"), load("roads")

KEEP, GATHERS = (100, 100), (103, 113)  # her keep, and where her slaves wait beside it
SLAVES = [61, 62, 63, 64, 65, 66]
GRANARY, ARMOURY, MARKET, HOVEL, FLETCHER, APPLES, HUT = 19, 11, 26, 1, 12, 32, 3
HIS, OTHER = 4, 5  # two enemies
THERE = (300, 100)  # where a house of his stands, 200 tiles from her keep
BOWMAN = 54  # how far an archer shoots, in tiles


def house(number, kind=GRANARY, corner=THERE, owner=HIS, burns=False):
    return raid.House(number, owner, kind, corner, burns)


def straight(start, houses):
    return {number: roads.straight(start, one) for number, one in houses.items()}


def picture(*theirs, at=None, tick=500, **more):
    """What she sees: these houses of her enemies, and her slaves: `at` {slave: tile}, all six at her keep by default."""
    at = dict.fromkeys(SLAVES, GATHERS) if at is None else at
    seen = {"tick": tick, "positions": dict(at), "army": {"raiders": sorted(at)}, "foes": []}
    seen.update(home=KEEP, gathers=GATHERS, claimed={}, roads=straight)
    return dict(seen, houses={one.number: one for one in theirs}, **more)


def everybody(tile, units=SLAVES):
    return dict.fromkeys(units, tile)


# --- the houses ---


def test_the_houses_of_her_enemies_that_are_worth_a_raid_and_whether_they_burn():
    columns = ["number", "owner", "type", "x", "y", "fire"]
    rows = [
        [1, HIS, GRANARY, 300, 100, 0],
        [2, HIS, HUT, 310, 100, 1],
        [3, 2, GRANARY, 100, 90, 0],  # her own
        [4, HIS, 41, 290, 100, 0],  # his keep does not burn
        [5, HIS, raid.CAMP, 290, 108, 0],
    ]
    found = raid.houses({"columns": columns, "rows": rows}, [HIS])
    assert sorted(found) == [1, 2, 5]
    granary = found[1]
    assert (granary.owner, granary.kind, granary.corner, granary.burns) == (HIS, 19, THERE, False)
    assert found[2].burns and granary.worth == raid.WORTH[GRANARY]
    # a list of the bridge without the column for the fire: nothing is said to burn
    older = {"columns": columns[:5], "rows": [row[:5] for row in rows]}
    assert not any(one.burns for one in raid.houses(older, [HIS]).values())


@pytest.mark.parametrize(
    ("off", "free"),
    [((4, 0), 0), ((5, 0), 1), ((0, -4), 0), ((2, 2), 0), ((10, 3), 6), ((-9, 12), 8)],
)
def test_the_free_tiles_between_two_houses(off, free):
    one, other = house(1), house(2, corner=(THERE[0] + off[0], THERE[1] + off[1]))
    assert raid.gap(one, other) == raid.gap(other, one) == free


def test_fire_jumps_to_a_house_of_the_same_owner_up_to_six_free_tiles_off():
    def beside(free, **more):
        return house(2, corner=(THERE[0] + 4 + free, THERE[1]), **more)

    chances = [raid.jumps(house(1), beside(free)) for free in range(8)]
    assert chances == [0.77] * 5 + [0.58] * 2 + [0.0]
    assert raid.jumps(house(1), beside(1, owner=OTHER)) == 0


def test_the_fire_of_a_house_takes_the_campground_beside_it_and_a_short_fire_does_less():
    # Daniel 25.12.2026: "[his words, kept local]"
    camp = house(9, raid.CAMP, (THERE[0] + 4 + 6, THERE[1]))
    assert raid.jumps(house(1, FLETCHER), camp) == raid.CAMP_JUMP
    assert raid.jumps(house(1, HOVEL), camp) == raid.CAMP_JUMP * raid.QUICK_SHARE
    farther = house(9, raid.CAMP, (THERE[0] + 4 + 7, THERE[1]))
    assert raid.jumps(house(1, FLETCHER), farther) == 0
    assert (
        raid.jumps(camp, house(1, FLETCHER)) == 0
    )  # it goes out by itself before it takes a house


@pytest.mark.parametrize(("kind", "side"), [(HUT, 3), (GRANARY, 4), (MARKET, 5)])
def test_a_slave_lights_a_house_from_the_tiles_around_it(kind, side):
    tiles = raid.ring(house(1, kind))
    assert len(tiles) == len(set(tiles)) == (side + 2) ** 2 - side**2
    x, y = THERE
    assert {(x - 1, y - 1), (x + side, y + side), (x, y - 1), (x - 1, y)} <= set(tiles)
    assert (x, y) not in tiles and (x + side - 1, y + side - 1) not in tiles


# --- the danger ---


@pytest.mark.parametrize(
    ("reach", "kind"), [(54, "bow"), (22, "sling"), (11, "sling"), (0, "blade")]
)
def test_each_kind_of_fighter_is_feared_as_far_as_it_was_measured(reach, kind):
    middle = 102  # the middle of a square of CELL tiles, for which the danger is reckoned once
    fear = raid.Fear([((middle, middle), reach)])
    rows = raid.KILLS[kind]
    for within, kills in rows:
        assert fear.at((middle + within // raid.CELL * raid.CELL, middle)) == (kills, raid.ALONE)
    beyond = (middle + (rows[-1][0] // raid.CELL + 1) * raid.CELL, middle)
    assert fear.at(beyond) == (0, raid.ALONE)
    # each of them kills his own
    two = raid.Fear([((middle, middle), reach)] * 2)
    assert two.at((middle, middle))[0] == pytest.approx(2 * rows[0][1])


def test_the_fire_beside_a_burning_house_reaches_every_slave():
    fear = raid.Fear([], [house(1, burns=True)])
    x, y = THERE
    inside = [(x - raid.HEAT, y), (x + 3 + raid.HEAT, y), (x, y + 3 + raid.HEAT)]
    assert [fear.at(tile) for tile in inside] == [(0, raid.ALONE + raid.FIRE)] * 3
    outside = [(x - raid.HEAT - 1, y), (x + 4 + raid.HEAT, y), (x, y + 4 + raid.HEAT)]
    assert [fear.at(tile) for tile in outside] == [(0, raid.ALONE)] * 3


def test_what_a_squad_loses_grows_with_every_tick_in_danger():
    archer = raid.Fear([((102, 102), BOWMAN)])
    near, far = (102, 102), (302, 102)
    kills = raid.KILLS["bow"][0][1]
    road = ([far, near, near], [0, 1000, 1100])
    squad, each = archer.losses(road)
    assert squad == pytest.approx((1000 + 100 + raid.LIGHTS) * kills / 1000)
    assert each == pytest.approx((1100 + raid.LIGHTS) * raid.ALONE / 1000)
    assert archer.losses(road, 0)[0] == pytest.approx(1100 * kills / 1000)
    # who stands there already has only the lighting before him
    assert archer.losses(([near], [0]))[0] == pytest.approx(raid.LIGHTS * kills / 1000)


def test_the_same_enemies_cost_a_big_squad_a_smaller_share_than_a_small_one():
    # the first probe of 26.12.2026: 70 squads of six came one after the other, and 349 of 423 slaves fell
    losses = (4.0, 0.0)
    chances = [raid.chance(losses, number) for number in (1, 6, 12, 48)]
    assert (
        chances == sorted(chances) and chances[0] < 0.02 and chances[1] < 0.4 and chances[3] > 0.9
    )
    # what kills each for himself, a fire, does so in a big squad, too
    assert raid.chance((4.0, 0.5), 48) == pytest.approx(chances[3] * math.exp(-0.5))


def test_the_share_that_is_left_is_that_of_a_number_that_falls_by_chance():
    assert raid.left(0, 6) == 1
    assert raid.left(10, 1) == pytest.approx(math.exp(-1))  # one slave: nobody may fall
    fall = [math.exp(-2) * 2**n / math.factorial(n) for n in range(3)]
    assert raid.left(20, 3) == pytest.approx((3 * fall[0] + 2 * fall[1] + fall[2]) / 3)


def test_how_many_fighters_a_computer_player_has_at_a_tick():
    shooters = raid.GARRISON[True]
    assert raid.garrison(True, 0) == raid.garrison(True, shooters[0][0]) == shooters[0][1]
    between = (shooters[0][0] + shooters[1][0]) / 2
    assert raid.garrison(True, between) == (shooters[0][1] + shooters[1][1]) / 2
    assert raid.garrison(True, 10**6) == shooters[-1][1]
    assert raid.garrison(False, 1500) == 0 < raid.garrison(False, 2600)


def test_who_comes_later_meets_the_fighters_he_recruits_until_then():
    camp = (102, 102)
    now, then = 1500, 3500
    fear = raid.Fear([(camp, BOWMAN)], (), now, then, [camp])
    bows = raid.garrison(True, then) / raid.garrison(True, now)
    assert bows > 1.5
    swords = raid.garrison(False, then) - raid.garrison(False, now)
    kills = raid.KILLS["bow"][0][1] * bows + swords * raid.KILLS["blade"][0][1]
    assert fear.at(camp)[0] == pytest.approx(kills)
    # far from his campground only the shooters are more
    off = (camp[0] + 44, camp[1])
    assert fear.at(off)[0] == pytest.approx(raid.KILLS["bow"][1][1] * bows)
    # and with no time in between nobody comes
    assert raid.Fear([(camp, BOWMAN)], (), now, now, [camp]).at(camp)[0] == raid.KILLS["bow"][0][1]


# --- what the fire is expected to cost him ---


def test_what_each_slave_adds_sums_up_to_what_is_expected_to_burn():
    one, two = house(1), house(2, MARKET, (THERE[0] + 6, THERE[1]))
    far = house(3, HOVEL, (THERE[0] + 60, THERE[1]))
    fires, gold = raid.Fires({1: one, 2: two, 3: far}), 0
    for number, chance in ((1, 0.5), (1, 0.4), (2, 0.3), (3, 0.9)):
        gold += fires.adds(number, chance)
        fires.send(number, chance)
    lit, jump = {1: 1 - 0.5 * 0.6, 2: 0.3}, raid.jumps(one, two)
    burnt = {
        1: 1 - (1 - lit[1]) * (1 - lit[2] * jump),
        2: 1 - (1 - lit[2]) * (1 - lit[1] * jump),
        3: 0.9,
    }
    assert gold == pytest.approx(sum(one.worth * burnt[one.number] for one in (one, two, far)))


def test_a_house_beside_one_that_burns_or_that_others_go_at_is_worth_less():
    one, two = house(1), house(2, MARKET, (THERE[0] + 6, THERE[1]))
    fresh = raid.Fires({1: one}).adds(1, 1.0)
    assert fresh == one.worth
    beside_fire = raid.Fires({1: one}, burning=[two]).adds(1, 1.0)
    assert beside_fire == pytest.approx(one.worth * (1 - raid.jumps(two, one)))
    others = raid.Fires({1: one}, sent={1: 0.6, 77: 0.9}).adds(1, 1.0)
    assert others == pytest.approx(one.worth * 0.4)


def test_the_fires_of_one_plan_leave_those_of_the_next_alone():
    fires = raid.Fires({1: house(1)})
    fires.copy().send(1, 0.9)
    assert fires.adds(1, 1.0) == raid.WORTH[GRANARY]


# --- the plan of a squad ---


def planned(*theirs, number=6, foes=(), start=GATHERS, **more):
    targets = {one.number: one for one in theirs if not one.burns}
    burning = [one for one in theirs if one.burns]
    ways = straight(start, {nr: one for nr, one in targets.items() if one.kind != raid.CAMP})
    return raid.plan(number, ways, targets, raid.Fear(foes, burning), burning, **more)


def test_without_a_house_or_a_way_there_is_no_plan():
    assert planned() is None
    assert planned(house(1, burns=True)) is None
    camp = house(9, raid.CAMP)  # nobody can light the campground itself
    assert raid.plan(6, straight(GATHERS, {9: camp}), {9: camp}, raid.Fear([])) is None
    assert raid.plan(6, {}, {1: house(1)}, raid.Fear([])) is None


def test_of_two_houses_equally_far_she_takes_the_one_that_costs_him_more():
    farm, granary = house(1, APPLES, (100, 300)), house(2, GRANARY, (300, 100))
    found = planned(farm, granary, start=(100, 100))
    assert (found.goals, found.first, found.owner) == ({2: 6}, 2, HIS)
    # and a small one beside her way rather than a big one at the end of the map
    beside = house(3, MARKET, (100, 120))
    assert planned(farm, granary, beside, start=(100, 100)).goals == {3: 6}


def test_each_slave_gets_the_house_where_he_adds_most_out_of_those_close_together():
    near = [house(1), house(2, MARKET, (300, 112)), house(3, HOVEL, (300, 88))]
    far = house(4, ARMOURY, (300, 100 + 4 + raid.GATHER + 1))
    found = planned(*near, far)
    assert set(found.goals) == {1, 2, 3} and sum(found.goals.values()) == 6
    assert set(planned(*near, house(4, ARMOURY, (300, 100 + 4 + raid.GATHER))).goals) == {
        1,
        2,
        3,
        4,
    }


def test_a_house_beside_his_campground_goes_before_an_equal_one_without_it():
    camp = house(9, raid.CAMP, (310, 100))
    found = planned(house(1, FLETCHER, (300, 60)), house(2, FLETCHER, (305, 100)), camp)
    assert found.first == 2 and 9 not in found.goals


def test_what_many_archers_stand_at_is_left_for_a_lesser_house_nobody_guards():
    granary, farm = house(1, GRANARY, (300, 100)), house(2, APPLES, (100, 300))
    guards = [((302, 102), BOWMAN)] * 60
    assert planned(granary, farm, start=(100, 100)).goals == {1: 6}
    assert planned(granary, farm, foes=guards, start=(100, 100)).goals == {2: 6}


def test_she_risks_her_slaves_for_what_is_worth_them_and_not_for_a_hut():
    # Daniel 25.12.2026: "[his words, kept local]"
    guards = [((302, 102), BOWMAN)] * 5
    found = planned(house(1), foes=guards)
    assert found.goals == {1: 6} and found.lost > 2
    assert found.gold > found.lost * raid.SLAVE_COSTS
    assert planned(house(1, HUT), foes=guards * 6) is None


def test_six_go_at_the_farms_outside_where_they_live_on_and_not_into_the_middle_of_his_castle():
    # probe 5 of 26.12.2026: the first six of both places went for the granary between six archers and six slingers.
    # Both squads fell without a fire
    middle = [house(1), house(2, MARKET, (300, 108)), house(3, HOVEL, (300, 92))]
    farms = [house(4, APPLES, (240, 60)), house(5, APPLES, (240, 68))]
    guards = [((302, 102), BOWMAN)] * 6 + [((302, 102), 22)] * 6
    found = planned(*middle, *farms, foes=guards)
    assert set(found.goals) == {4, 5} and found.lost < 1
    # a wave goes into the middle: most of it gets there
    assert set(planned(*middle, *farms, foes=guards, number=24).goals) >= {1, 2, 3}


def test_what_slaves_of_hers_go_at_already_counts_in_the_plan_of_the_next_squad():
    # Daniel 25.12.2026, watching both of her places raid: "[his words, kept local]"
    granary, market = house(1, GRANARY, (300, 100)), house(2, MARKET, (300, 140))
    assert planned(granary, market).goals == {1: 6}
    assert planned(granary, market, sent={1: 0.95}).goals == {2: 6}


def test_a_plan_says_what_it_is_expected_to_cost_him_and_her():
    found = planned(house(1), number=2)
    chance = found.chances[1]
    assert found.gold == pytest.approx(raid.WORTH[GRANARY] * (1 - (1 - chance) ** 2))
    assert found.lost == pytest.approx(2 * (1 - chance))
    assert found.ticks == roads.straight(GATHERS, house(1))[1][-1]
    # who falls costs her his price and the houses he would have gone on to
    net = found.gold - found.lost * (raid.SLAVE_COSTS + raid.LIFE)
    assert found.score == pytest.approx(net / (found.ticks + raid.LIGHTS + raid.PAUSE))


def test_what_a_slave_brings_counts_by_the_time_it_takes_him_and_not_by_that_to_the_first_house():
    # else a squad of two is sent first at the house next to it, which another slave lights already
    near, far = house(1, MARKET, (110, 100)), house(2, MARKET, (110 + 5 + raid.GATHER, 100))
    found = planned(near, far, number=2, start=(100, 100), sent={1: 0.99})
    assert found.first == 2 and found.goals[2] == 1


# --- her squads ---

CLUSTER = (house(1), house(2, MARKET, (300, 108)), house(3, HOVEL, (300, 92)))


def left(*tiles):
    """All six so many tiles before the granary of the cluster."""
    return everybody((299 - tiles[0], 101))


def test_six_slaves_set_off_together_at_one_house():
    raids = raid.Raids()
    goals = raids.decide(picture(*CLUSTER))
    assert sorted(goals) == SLAVES and len(set(goals.values())) == 1
    assert raids.tally["sent"] == 6
    ((units, found, kinds),) = raids.sent
    assert units == SLAVES and found.first == goals[61] and found.owner == HIS
    assert kinds == {number: one.kind for number, one in enumerate(CLUSTER, 1)}
    assert (raids.tally["gold"], raids.tally["fall"]) == (found.gold, found.lost)
    # said once
    raids.decide(picture(*CLUSTER, tick=501))
    assert raids.sent == [] and raids.tally["sent"] == 6


def test_on_the_way_they_stay_together_and_close_to_it_each_gets_his_own_house():
    raids = raid.Raids()
    first = raids.decide(picture(*CLUSTER))[61]
    half_way = raids.decide(picture(*CLUSTER, at=left(100), tick=1500))
    assert half_way == dict.fromkeys(SLAVES, first)
    close = raids.decide(picture(*CLUSTER, at=left(raid.STRIKE // 10 - 1), tick=2200))
    assert sorted(close) == SLAVES and set(close.values()) == {1, 2, 3}


def test_the_squad_parts_when_its_time_has_come_not_only_when_its_plan_is_old():
    raids = raid.Raids()
    raids.out = set(SLAVES)
    goals = raids.decide(picture(*CLUSTER, at=left(35), tick=1000))
    assert len(set(goals.values())) == 1
    part = 1000 + 35 * roads.PACE - raid.STRIKE
    assert part - 1000 < raid.AGAIN
    assert raids.decide(picture(*CLUSTER, at=left(31), tick=part - 1)) == goals
    apart = raids.decide(picture(*CLUSTER, at=left(30), tick=part))
    assert set(apart.values()) == {1, 2, 3}


def test_the_plan_is_made_anew_after_a_while_and_not_at_every_picture():
    asked = []

    def ways(start, houses):
        asked.append(start)
        return straight(start, houses)

    raids = raid.Raids()
    raids.decide(picture(*CLUSTER, roads=ways))
    asked.clear()
    for later in (1, raid.AGAIN - 1):
        raids.decide(picture(*CLUSTER, at=left(150), tick=500 + later, roads=ways))
    assert asked == []
    raids.decide(picture(*CLUSTER, at=left(150), tick=500 + raid.AGAIN, roads=ways))
    assert asked == [(149, 101)]


def test_who_is_at_his_house_keeps_it_however_old_the_plan_is():
    # the first probe of 26.12.2026: of 76 slaves who had come to their house 54 were sent to another one before it
    # burnt, by a plan that was made anew every AGAIN ticks (ankunft.py) - six of them went to and fro between two farms
    raids = raid.Raids()
    raids.out = set(SLAVES)
    goals = raids.decide(picture(*CLUSTER, at=left(5), tick=2200))
    assert set(goals.values()) == {1, 2, 3}
    better = house(4, GRANARY, (300, 96))
    beside = {nr: (299, CLUSTER[goal - 1].corner[1]) for nr, goal in goals.items()}
    for later in (100, raid.AGAIN, raid.AGAIN + 40):
        seen = picture(*CLUSTER, better, at=beside, tick=2200 + later)
        assert raids.decide(seen) == goals


def test_when_a_house_burns_its_slaves_go_on_to_the_next_one_at_the_same_picture():
    raids = raid.Raids()
    raids.out = set(SLAVES)
    goals = raids.decide(picture(*CLUSTER, at=left(5)))
    his = [nr for nr, goal in goals.items() if goal == 1]
    others = {nr: goal for nr, goal in goals.items() if goal != 1}
    assert his and set(others.values()) == {2, 3}
    tiles = {**left(5), **everybody((299, 101), his)}
    fletcher = house(4, FLETCHER, (300, 116))  # nobody goes at it yet
    raids.decide(picture(*CLUSTER, fletcher, at=tiles, tick=540))
    burning = (house(1, burns=True), *CLUSTER[1:], fletcher)
    after = raids.decide(picture(*burning, at=tiles, tick=700))
    assert after == {**others, **everybody(4, his)}
    assert raids.tally["lit"] == {GRANARY: 1} and raids.tally["spread"] == {}
    # the fire takes the next one, nobody stands at it
    spread = (burning[0], house(2, MARKET, (300, 108), burns=True), CLUSTER[2], fletcher)
    last = raids.decide(picture(*spread, at=tiles, tick=720))
    assert set(last.values()) == {3, 4}
    assert raids.tally["lit"] == {GRANARY: 1} and raids.tally["spread"] == {MARKET: 1}


def test_a_fire_her_slaves_have_nothing_to_do_with_is_not_counted_as_theirs():
    raids = raid.Raids()
    far = house(8, MARKET, (300, 300), burns=True)
    raids.decide(picture(*CLUSTER, far))
    assert raids.tally["lit"] == raids.tally["spread"] == {}


def test_with_nothing_left_to_light_they_go_home_and_wait_for_the_next_raid():
    raids = raid.Raids()
    raids.out = set(SLAVES)
    raids.decide(picture(house(1), at=left(1)))
    assert raids.decide(picture(house(1, burns=True), at=left(1), tick=700)) == {}
    assert raids.out == set(SLAVES)  # on their way home they are no recruits
    home = picture(house(1, burns=True), tick=2700)
    assert raids.decide(home) == {} and raids.out == set() and raids.waits(home) == 6
    # a new house of his: off again
    again = raids.decide(picture(house(1, burns=True), house(5, corner=(300, 200)), tick=2950))
    assert again == dict.fromkeys(SLAVES, 5) and raids.tally["sent"] == 6


def test_fewer_than_six_wait_for_the_others_but_not_for_ever():
    raids, three = raid.Raids(), everybody(GATHERS, SLAVES[:3])
    assert raids.decide(picture(*CLUSTER, at=three, tick=500)) == {}
    assert raids.decide(picture(*CLUSTER, at=three, tick=500 + raid.PATIENCE - 1)) == {}
    goals = raids.decide(picture(*CLUSTER, at=three, tick=500 + raid.PATIENCE))
    assert sorted(goals) == SLAVES[:3]
    # the wait begins anew with the next one who comes
    later = 500 + raid.PATIENCE + 10
    tiles = {**everybody((150, 100), SLAVES[:3]), 90: GATHERS}
    assert 90 not in raids.decide(picture(*CLUSTER, at=tiles, tick=later))
    assert raids.since == later


def test_a_recruit_on_his_way_from_the_post_is_not_sent_off_alone():
    raids = raid.Raids()
    on_his_way = (KEEP[0] + raid.WAITING + 1, KEEP[1])
    tiles = {61: on_his_way}
    for tick in (500, 500 + raid.PATIENCE, 500 + 2 * raid.PATIENCE):
        seen = picture(*CLUSTER, at=tiles, tick=tick)
        assert raids.decide(seen) == {} and raids.waits(seen) == 1
    assert raids.since is None  # his wait begins when he has come to her keep
    raids.decide(picture(*CLUSTER, at={61: (KEEP[0] + raid.WAITING, KEEP[1])}, tick=3000))
    assert raids.since == 3000


def test_who_falls_is_counted_and_the_others_go_on():
    raids = raid.Raids()
    goals = raids.decide(picture(*CLUSTER))
    alive = SLAVES[2:]
    after = raids.decide(picture(*CLUSTER, at=everybody((200, 100), alive), tick=600))
    assert after == {nr: goals[nr] for nr in alive} and raids.tally["lost"] == 2


def test_a_house_that_does_not_burn_though_somebody_stands_at_it_is_given_up():
    raids = raid.Raids()
    raids.out = {61}
    beside = {61: (299, 101)}
    two = (house(1), house(5, corner=(300, 160)))
    assert raids.decide(picture(*two, at=beside, tick=500)) == {61: 1}
    assert raids.decide(picture(*two, at=beside, tick=540)) == {61: 1}
    assert raids.decide(picture(*two, at=beside, tick=540 + raid.VAIN - 1)) == {61: 1}
    assert raids.decide(picture(*two, at=beside, tick=540 + raid.VAIN)) == {61: 5}
    # and nobody goes there for as long as a house that was put out does not burn
    again = 540 + raid.VAIN + raid.FIREPROOF
    assert raids.decide(picture(two[0], tick=again - 1)) == {}
    assert raids.decide(picture(two[0], tick=again + raid.AGAIN)) == dict.fromkeys(SLAVES, 1)


def test_a_house_that_was_put_out_is_no_goal_until_it_can_burn_again():
    raids = raid.Raids()
    raids.decide(picture(house(1, burns=True), tick=500))
    put_out = 500 + raid.FIREPROOF
    assert raids.decide(picture(house(1), tick=put_out - 1)) == {}
    assert raids.decide(picture(house(1), tick=put_out + raid.AGAIN)) == dict.fromkeys(SLAVES, 1)


def test_a_squad_on_its_way_turns_to_another_enemy_only_when_nothing_of_the_first_is_left():
    raids = raid.Raids()
    market = house(1, MARKET)
    assert raids.decide(picture(market)) == dict.fromkeys(SLAVES, 1)
    # an enemy beside their way has built what costs him more
    near = house(7, GRANARY, (200, 130), owner=OTHER)
    tiles = everybody((180, 100))
    later = picture(market, near, at=tiles, tick=500 + raid.AGAIN)
    assert raids.decide(later) == dict.fromkeys(SLAVES, 1)
    gone = picture(near, at=tiles, tick=501 + raid.AGAIN)
    assert raids.decide(gone) == dict.fromkeys(SLAVES, 7)


def test_a_squad_turns_to_another_enemy_when_no_way_leads_to_the_first_one_any_more():
    raids = raid.Raids()
    market, granary = house(1, MARKET), house(7, GRANARY, (200, 130), owner=OTHER)
    raids.decide(picture(market))

    def walled_in(start, houses):
        return straight(start, {nr: one for nr, one in houses.items() if one.owner != HIS})

    tiles = everybody((180, 100))
    later = picture(market, granary, at=tiles, tick=500 + raid.AGAIN, roads=walled_in)
    assert raids.decide(later) == dict.fromkeys(SLAVES, 7)


def test_a_slave_who_lights_a_house_goes_on_with_it_when_the_others_need_a_new_one():
    raids = raid.Raids()
    raids.out = {61, 62}
    hovel, market = house(3, HOVEL, (300, 95)), house(2, MARKET, (300, 108))
    tiles = {61: (299, 96), 62: (299, 109)}
    goals = raids.decide(picture(hovel, market, at=tiles, tick=500))
    assert goals == {61: 3, 62: 2}
    raids.decide(picture(hovel, market, at=tiles, tick=540))
    # his house burns, and one that costs the enemy more than the hovel stands beside both of them
    armoury, burning = house(8, ARMOURY, (300, 100)), house(2, MARKET, (300, 108), burns=True)
    after = raids.decide(picture(hovel, armoury, burning, at=tiles, tick=580))
    assert after == {61: 3, 62: 8}
    # and how long he stands at it already is not forgotten: a hovel that does not burn is given up in time
    given_up = 540 + raid.VAIN
    assert raids.decide(picture(hovel, at=tiles, tick=given_up - 1))[61] == 3
    assert 61 not in raids.decide(picture(hovel, at=tiles, tick=given_up))


def test_what_one_squad_of_hers_goes_at_counts_in_the_plan_of_the_next():
    raids = raid.Raids()
    raids.out = set(SLAVES)
    granary, market = house(1), house(2, MARKET, (300, 160))
    tiles = {**everybody((150, 100), SLAVES[:3]), **everybody((150, 160), SLAVES[3:])}
    # both squads alone would go at the granary
    assert set(raids.decide(picture(granary, market, at=tiles)).values()) == {1}
    after = raids.decide(picture(granary, market, at=tiles, tick=501))
    assert after == {**everybody(1, SLAVES[:3]), **everybody(2, SLAVES[3:])}


def test_two_squads_far_from_each_other_are_led_apart_one_at_a_picture():
    asked = []

    def ways(start, houses):
        asked.append(start)
        return straight(start, houses)

    raids = raid.Raids()
    raids.out = set(SLAVES)
    west, east = everybody((150, 100), SLAVES[:3]), everybody((150, 200), SLAVES[3:])
    seen = picture(*CLUSTER, house(4, FLETCHER, (300, 200)), at={**west, **east}, roads=ways)
    assert sorted(raids.decide(seen)) == SLAVES[:3]
    assert sorted(raids.decide(dict(seen, tick=501))) == SLAVES
    assert asked == [(150, 100), (150, 200)]


def test_slaves_belong_to_one_squad_as_far_as_one_stands_near_the_next():
    step = raid.TOGETHER
    chain = {1: (100, 100), 2: (100 + step, 100), 3: (100 + 2 * step, 100)}
    chain[4] = (100 + 3 * step + 1, 100)
    assert raid.Raids._squads(list(chain), chain) == [[1, 2, 3], [4]]


def test_what_her_slaves_go_at_is_told_to_her_other_places_with_its_chance():
    raids = raid.Raids()
    assert raids.claims() == {}
    raids.decide(picture(house(1)))
    chance = raids.chances[61]
    assert 0 < chance < 1
    assert raids.claims() == {1: pytest.approx(1 - (1 - chance) ** 6)}
    # what another place goes at counts, and so another house is chosen
    other = raid.Raids()
    two = (house(1), house(5, MARKET, (300, 160)))
    assert set(other.decide(picture(*two)).values()) == {1}
    other = raid.Raids()
    assert set(other.decide(picture(*two, claimed={1: 0.95})).values()) == {5}


def test_what_a_new_wave_would_bring_is_reckoned_from_her_keep_and_kept_for_a_while():
    raids = raid.Raids()
    seen = picture(*CLUSTER, at={}, tick=500)
    offer = raids.offer(seen)
    enemy, gold, size = offer
    assert enemy == HIS and gold >= raid.PAYS and size == raid.SQUAD
    assert raids.offer(picture(at={}, tick=500 + raid.SURVEY - 1)) == offer
    assert raids.offer(picture(at={}, tick=500 + raid.SURVEY)) is None
    # after a load the tick is smaller: reckoned anew
    assert raids.offer(picture(*CLUSTER, at={}, tick=500)) == offer


TOWN = [
    house(number, kind, (300 + 12 * (number % 4), 60 + 12 * (number // 4)))
    for number, kind in enumerate([GRANARY, ARMOURY, MARKET, HOVEL, FLETCHER] * 4)
]
GUARDS = [((318, 90), BOWMAN)] * 24


def test_against_many_guards_she_reckons_with_a_wave_and_not_with_six():
    ways = straight(GATHERS, {one.number: one for one in TOWN})
    targets = {one.number: one for one in TOWN}
    late = raid.GARRISON[False][-1][0]  # his fighters do not get more any more
    found = raid.plans(raid.SIZES, ways, targets, raid.Fear(GUARDS))
    worth = {
        size: (one.gold - one.lost * raid.SLAVE_COSTS) / size if one else 0
        for size, one in found.items()
    }
    _enemy, gold, size = raid.Raids().offer(picture(*TOWN, at={}, foes=GUARDS, tick=late))
    assert gold == pytest.approx(worth[size]) and size > raid.SQUAD
    best = max(worth.values())
    assert worth[size] >= raid.ENOUGH * best  # nearly as good as the best one
    assert all(gold < raid.ENOUGH * best for n, gold in worth.items() if n < size)  # no fewer do


def test_a_wave_sets_off_when_as_many_wait_as_it_was_reckoned_for():
    raids, size = raid.Raids(), raid.Raids().offer(picture(*TOWN, at={}, foes=GUARDS))[2]
    few = everybody(GATHERS, range(1, size))
    assert raids.decide(picture(*TOWN, at=few, foes=GUARDS, tick=500)) == {}
    enough = everybody(GATHERS, range(1, size + 1))
    goals = raids.decide(picture(*TOWN, at=enough, foes=GUARDS, tick=540))
    assert len(goals) == size and len(set(goals.values())) == 1
    # and they are sent at more houses than one, farther from each other than those of a small squad
    ((_units, found, _kinds),) = raids.sent
    first = TOWN[found.first]
    assert max(raid.gap(first, TOWN[goal]) for goal in found.goals) > raid.GATHER


def test_when_more_wait_than_a_wave_takes_the_others_stay_for_the_next_one():
    raids = raid.Raids()
    many = everybody(GATHERS, range(1, 90))
    seen = picture(*TOWN, at=many, foes=GUARDS, tick=3000)
    size = raids.offer(seen)[2]
    assert raid.SQUAD < size < len(many)
    assert sorted(raids.decide(seen)) == list(range(1, size + 1))
    # at the next picture the next wave, as long as there is something left that is worth it
    more = raids.decide(dict(seen, tick=3040))
    assert len(more) == 2 * size


def test_a_big_wave_goes_at_houses_all_over_his_castle_a_small_one_at_those_close_together():
    ways, targets = straight(GATHERS, dict(enumerate(TOWN))), dict(enumerate(TOWN))
    found = raid.plans((2 * raid.SQUAD, 2 * raid.SQUAD + 1), ways, targets, raid.Fear([]))
    widest = [
        max(raid.gap(TOWN[one.first], TOWN[goal]) for goal in one.goals) for one in found.values()
    ]
    assert widest[0] <= raid.GATHER < widest[1] <= raid.WIDE


def test_slaves_wait_at_home_while_a_raid_does_not_pay():
    raids = raid.Raids()
    hut = picture(house(1, HUT), tick=3000)
    assert raids.decide(hut) == {} and raids.sent == [] and raids.waits(hut) == 6
    # out there they take what they find
    raids = raid.Raids()
    raids.out = set(SLAVES)
    assert raids.decide(picture(house(1, HUT), at=left(30), tick=3000)) == everybody(1)


def test_of_each_enemy_the_nearest_houses_are_looked_at():
    asked = []

    def ways(start, houses):
        asked.append(sorted(houses))
        return straight(start, houses)

    many = [house(nr, HOVEL, (200 + 5 * nr, 100)) for nr in range(raid.CANDIDATES + 5)]
    his = house(900, GRANARY, (390, 300), owner=OTHER)
    raid.Raids().offer(picture(*many, his, at={}, roads=ways))
    assert asked == [list(range(raid.CANDIDATES)), [900]]


def test_a_raid_that_costs_him_little_for_each_slave_gets_no_new_ones():
    cheap = picture(house(1, HUT), at={})
    assert raid.Raids().offer(cheap) is None
    assert raid.plan(6, straight(GATHERS, cheap["houses"]), cheap["houses"], raid.Fear([]))


def test_a_house_carries_the_health_the_list_names():
    table = {
        "columns": ["number", "owner", "type", "x", "y", "health"],
        "rows": [[7, 4, 19, 10, 20, 140]],
    }
    assert raid.houses(table, (4,))[7].health == 140
    without = {"columns": table["columns"][:5], "rows": [table["rows"][0][:5]]}
    assert raid.houses(without, (4,))[7].health == 0


# --- she believes her plans as much as they have come true (Daniel 24.12.2026: "[his words, kept local]") ---


def test_a_raid_that_brought_nothing_makes_her_believe_less_once_it_is_over():
    raids = raid.Raids()
    raids.decide(picture(*CLUSTER))
    promised = raids.sent[0][1].gold
    assert promised > 0 and raids.believed() == 1
    # as long as one of them is out it is not over
    raids.decide(picture(*CLUSTER, at={61: (200, 100)}, tick=1500))
    assert raids.believed() == 1
    raids.decide(picture(*CLUSTER, at={}, tick=1600))
    assert raids.believed() == pytest.approx(raid.TRUST / (promised + raid.TRUST))
    # counted once, and half of it after a while: then she tries it again
    raids.decide(picture(*CLUSTER, at={}, tick=1600 + raid.FORGETS))
    assert raids.promised == pytest.approx(promised / 2)
    raids.decide(picture(*CLUSTER, at={}, tick=1600 + 2 * raid.FORGETS))
    assert raids.believed() == pytest.approx(raid.TRUST / (promised / 4 + raid.TRUST))


def test_what_came_makes_her_believe_more_but_never_more_than_the_plan():
    raids = raid.Raids()
    raids.out = set(SLAVES)
    beside = left(1)
    raids.decide(picture(*CLUSTER, at=beside, tick=1000))
    raids.promised = 2000.0
    goal = CLUSTER[raids.goals[61] - 1]
    burning = [house(one.number, one.kind, one.corner, burns=one is goal) for one in CLUSTER]
    raids.decide(picture(*burning, at=beside, tick=1000))
    worth = raid.WORTH[goal.kind]
    assert raids.came() == raids.brought == worth
    assert raids.believed() == pytest.approx((worth + raid.TRUST) / (2000 + raid.TRUST))
    # what came is forgotten like what was promised; the tally of the match is not
    raids.decide(picture(*burning, at={}, tick=1000 + raid.FORGETS))
    assert (raids.came(), raids.brought) == (worth, pytest.approx(worth / 2))
    raids.brought = 10 * raids.promised
    assert raids.believed() == 1


def test_after_a_load_the_tick_is_smaller_and_nothing_is_forgotten_or_grows():
    raids = raid.Raids()
    raids.decide(picture(*CLUSTER, at={}, tick=9000))
    raids.promised, raids.brought = 800.0, 100.0
    raids.decide(picture(*CLUSTER, at={}, tick=500))
    assert (raids.promised, raids.brought) == (800, 100)


def test_who_no_longer_believes_her_plans_sends_nobody_and_wants_no_new_slaves():
    fresh, burnt_child = raid.Raids(), raid.Raids()
    seen = picture(*CLUSTER)
    _enemy, gold, size = fresh.offer(seen)
    burnt_child.promised = 4 * raid.TRUST
    offer = burnt_child.offer(seen)
    assert offer is None or offer[1] < gold
    burnt_child = raid.Raids()
    burnt_child.promised = 100 * raid.TRUST
    assert burnt_child.offer(seen) is None
    assert burnt_child.decide(seen) == {} and burnt_child.waits(seen) == len(SLAVES)
    assert size == raid.SQUAD and sorted(fresh.decide(seen)) == SLAVES


# --- what no test had noticed when it was broken on purpose (reihenweise_kaputt.py, 26.12.2026) ---


def test_only_his_shooters_become_more_and_new_blades_stand_at_his_campground():
    now, then = 1000, 6000
    more = raid.garrison(True, then) / raid.garrison(True, now)
    new = raid.garrison(False, then) - raid.garrison(False, now)
    assert more > 1 and new > 0
    tile = (raid.CELL * 50 + raid.CELL // 2, raid.CELL * 50 + raid.CELL // 2)
    for reach, times in ((0, 1), (BOWMAN, more)):
        quiet, grown = raid.Fear([(tile, reach)]), raid.Fear([(tile, reach)], (), now, then)
        assert grown.at(tile)[0] == pytest.approx(times * quiet.at(tile)[0])
    blade = raid.Fear([(tile, 0)]).at(tile)[0]
    assert raid.Fear([], (), now, then, [tile]).at(tile)[0] == pytest.approx(new * blade)


def test_beside_one_of_two_burning_houses_is_beside_a_fire():
    near, far = house(1, burns=True), house(2, corner=(400, 100), burns=True)
    assert raid.Fear([], [near, far]).beside_fire((299, 100))
    assert not raid.Fear([], [near, far]).beside_fire((350, 100))


def test_the_middle_one_of_a_squad():
    assert raid.middle_of([1, 2, 3], {1: (0, 0), 2: (10, 0), 3: (12, 0)}) == 2


def test_the_house_a_plan_begins_with_has_a_slave():
    ways = straight(GATHERS, {one.number: one for one in TOWN})
    targets = {one.number: one for one in TOWN}
    takes = {nr: ways[nr][1][-1] + 550 for nr in targets}
    chances = dict.fromkeys(targets, 0.5)
    for start in targets:
        fires = raid.Fires(targets, (), {})
        plan = raid._together(2, start, targets, takes, chances, fires, raid.GATHER)
        assert start in plan.goals


def test_two_who_go_at_a_house_light_it_more_likely_than_one():
    raids = raid.Raids()
    raids.aims, raids.chances = {61: 1, 62: 1, 63: 2}, {61: 0.5, 62: 0.5, 63: 0.25}
    assert raids.claims() == {1: 0.75, 2: 0.25}


def test_who_is_out_waits_for_nothing():
    raids = raid.Raids()
    raids.out, raids.goals = {61, 62}, {62: 1, 63: 1}
    assert raids.waits(picture(*CLUSTER)) == 3


def test_when_nobody_waits_any_more_the_time_of_the_next_ones_begins_anew():
    raids, three = raid.Raids(), everybody(GATHERS, SLAVES[:3])
    raids.decide(picture(*CLUSTER, at=three, tick=500))
    raids.decide(picture(*CLUSTER, at={}, tick=600))
    raids.decide(picture(*CLUSTER, at=three, tick=700))
    assert raids.decide(picture(*CLUSTER, at=three, tick=500 + raid.PATIENCE)) == {}
    assert sorted(raids.decide(picture(*CLUSTER, at=three, tick=700 + raid.PATIENCE))) == SLAVES[:3]


def test_the_squad_whose_plan_is_the_oldest_comes_first():
    raids = raid.Raids()
    raids.out = set(SLAVES)
    west, east = everybody((150, 100), SLAVES[:3]), everybody((150, 200), SLAVES[3:])
    raids.planned = {**everybody(400, SLAVES[:2]), 63: 90, **everybody(100, SLAVES[3:])}
    raids.goals, raids.parts = everybody(1), everybody(9999)
    raids.aims, raids.chances = everybody(1), everybody(0.1)
    seen = picture(*CLUSTER, at={**west, **east}, tick=700)
    raids.decide(seen)
    assert raids.planned[61] == 700 and raids.planned[64] == 100


def test_who_stands_beside_a_house_and_who_only_stands_in_line_with_it():
    at, side = house(1), house(1).side
    x, y = at.corner
    for tile in ((x - 2, y - 2), (x + side + 1, y + side + 1)):
        assert raid.Raids._at(tile, at)
    for tile in ((x - 3, y), (x + side + 2, y), (x, y + 60), (x + 60, y)):
        assert not raid.Raids._at(tile, at)


def test_who_went_away_from_his_house_has_his_time_anew():
    raids = raid.Raids()
    raids.out = {61}
    beside, away = {61: (299, 101)}, {61: (290, 101)}
    one = house(1)
    for tick, at in ((500, beside), (540, beside), (600, away), (700, beside)):
        assert raids.decide(picture(one, at=at, tick=tick)) == {61: 1}
    assert raids.decide(picture(one, at=beside, tick=540 + raid.VAIN)) == {61: 1}
    assert raids.decide(picture(one, at=beside, tick=700 + raid.VAIN)) == {}


def test_a_fire_that_jumped_from_a_house_that_is_not_hers_is_not_hers():
    raids = raid.Raids()
    first, second = house(1, burns=True), house(2, MARKET, (300, 108), burns=True)
    raids.decide(picture(first, house(2, MARKET, (300, 108)), at={}))
    raids.decide(picture(first, second, at={}, tick=600))
    assert raids.tally["spread"] == {}


def test_the_danger_is_reckoned_for_the_tick_they_come_at(monkeypatch):
    asked = []

    class Seen(raid.Fear):
        def __init__(self, foes, fires=(), now=0, then=0, camps=()):
            asked.append((len(fires), now, then, list(camps)))
            super().__init__(foes, fires, now, then, camps)

    monkeypatch.setattr(raid, "Fear", Seen)
    near, far = house(1), house(2, corner=(340, 100))
    camp = house(7, raid.CAMP, (320, 120))
    burning = house(3, corner=(300, 200), burns=True)
    seen = picture(near, far, camp, burning, tick=500)
    raid.Raids().offer(seen)
    first = straight(GATHERS, {1: near})[1][1][-1]
    assert asked == [(1, 500, 500 + first, [(320, 120)])]


def test_what_others_go_at_and_what_she_goes_at_count_together(monkeypatch):
    seen = []
    monkeypatch.setattr(raid, "plans", lambda *a: seen.append(a[5]) or dict.fromkeys(a[0]))
    raids = raid.Raids()
    raids._plans(picture(*CLUSTER, claimed={1: 0.5, 2: 0.2}), (6,), GATHERS, {1: 0.5})
    assert seen == [{1: 0.75, 2: 0.2}]


def test_who_goes_at_a_house_already_keeps_it_when_the_squad_is_led_anew():
    raids = raid.Raids()
    raids.out = set(SLAVES)
    goals = raids.decide(picture(*CLUSTER, at=left(5), tick=1000))
    raids.parts = everybody(9999)
    # the farthest of them were given the hovel before: they keep it though others stand nearer
    raids.aims = {**goals, **{}}
    again = raids.decide(picture(*CLUSTER, at=left(5), tick=1000 + raid.AGAIN))
    assert again == goals


def test_the_slaves_who_fall_count_against_a_raid():
    class Found:
        gold, lost = 6 * raid.PAYS + 3 * raid.SLAVE_COSTS, 3

    raids = raid.Raids()
    assert raids._pays(Found, 6)
    Found.lost = 4
    assert not raids._pays(Found, 6)


def test_who_has_all_his_fighters_already_gets_no_new_ones():
    late = raid.GARRISON[False][-1][0]
    fear = raid.Fear([], now=late, then=late + 5000, camps=[THERE])
    assert fear.at(THERE)[0] == 0


def test_a_house_that_still_burns_at_a_late_look_is_counted_once():
    raids = raid.Raids()
    raids.goals = {61: 1}
    beside = everybody((THERE[0] - 1, THERE[1]), [61])
    for tick in (500, 500 + raid.FIREPROOF + 10, 500 + raid.FIREPROOF + 50):
        raids.decide(picture(house(1, burns=True), at=beside, tick=tick))
        raids.goals = {61: 1}
    assert raids.tally["lit"] == {GRANARY: 1}


def test_a_number_that_belongs_to_another_man_of_hers_now_goes_at_no_house():
    raids = raid.Raids()
    seen = picture(house(1))
    raids.decide(seen)
    assert set(raids.goals) == set(SLAVES)
    later = picture(house(1), tick=540)
    later["army"] = {"raiders": SLAVES[1:]}  # 61 still stands there, but he is no slave
    raids.decide(later)
    assert 61 not in raids.goals


def test_a_small_squad_tries_more_houses_to_begin_with_than_a_wave(monkeypatch):
    asked = []
    real = raid._together

    def counted(number, start, *more):
        asked.append((number, start))
        return real(number, start, *more)

    monkeypatch.setattr(raid, "_together", counted)
    many = {n: house(n, HOVEL, (THERE[0] + 8 * n, THERE[1])) for n in range(1, 21)}
    raid.plans((raid.SQUAD, 2 * raid.SQUAD + 1), straight(KEEP, many), many, raid.Fear([]))
    starts = [sum(number == size for number, _start in asked) for size in (6, 13)]
    assert starts == [raid.FIRST, raid.FEWER]


@pytest.mark.parametrize(
    ("last_seen", "burns_after", "counts"),
    [
        ((THERE[0] - 1, THERE[1]), 50, True),  # he stood at it
        (
            (THERE[0] - 6, THERE[1]),
            50,
            True,
        ),  # five ticks a tile short of it: he can have got there
        ((THERE[0] - 9, THERE[1]), 50, False),  # he cannot
        ((THERE[0] - 1, THERE[1]), 50 + raid.LIT_BY, True),
        ((THERE[0] - 1, THERE[1]), 60 + raid.LIT_BY, False),  # so late it is not his fire
    ],
)
def test_the_fire_of_a_slave_who_fell_at_his_house_is_hers(last_seen, burns_after, counts):
    # the eleventh checker's R3 (26.12.2026): 895 of 1,880 gold were counted, and she believed her raids too little
    raids = raid.Raids()
    beside = house(2, HOVEL, (THERE[0] + 5, THERE[1]))
    raids.decide(picture(house(1), beside, at={61: last_seen}, tick=1000))
    raids.goals, raids.out = {61: 1}, {61}
    raids.decide(picture(house(1), beside, at={61: last_seen}, tick=1000))
    raids.decide(picture(house(1), beside, at={}, tick=1050))  # he is gone
    burning = [house(1, burns=True), beside]
    raids.decide(picture(*burning, at={}, tick=1000 + burns_after))
    assert raids.tally["lit"] == ({GRANARY: 1} if counts else {})
    # and what his fire takes is hers, too
    both = [house(1, burns=True), house(2, HOVEL, (THERE[0] + 5, THERE[1]), burns=True)]
    raids.decide(picture(*both, at={}, tick=1040 + burns_after))
    assert raids.tally["spread"] == ({HOVEL: 1} if counts else {})
    assert raids.brought == pytest.approx(raids.came(), rel=0.02)


def test_after_a_load_no_earlier_visit_counts():
    raids = raid.Raids()
    raids.stood = {1: (5000, True)}
    raids.decide(picture(house(1, burns=True), at={}, tick=600))
    assert raids.tally["lit"] == {} and raids.stood == {}


def test_after_a_new_start_slaves_beside_his_house_go_on_with_their_raid():
    # the eleventh checker's R13 (26.12.2026): they were sent home
    beside, post = (THERE[0] - 8, THERE[1]), (KEEP[0] + 60, KEEP[1])
    raids = raid.Raids()
    told = raids.decide(picture(house(1), at=everybody(beside)))
    assert told == dict.fromkeys(SLAVES, 1) and raids.sent == []
    # who is nearer to her keep is a recruit on his way there, also when she sees him first
    raids = raid.Raids()
    assert raids.decide(picture(house(1), at=everybody(post))) == {} and raids.out == set()
    # and that holds for her first look only
    raids.decide(picture(house(1), at={**everybody(post), 70: beside}, tick=540))
    assert raids.out == set()


# --- a wave on its way keeps to its house (the eleventh checker's R2, 26.12.2026) ---


def under_way(*theirs, tick=1000, tiles=150, **more):
    """Six who are on their way to house 1, and what she tells them at this picture."""
    raids = raid.Raids()
    raids.out = set(SLAVES)
    raids.goals = dict.fromkeys(SLAVES, 1)
    raids.aims, raids.chances = dict(raids.goals), dict.fromkeys(SLAVES, 0.5)
    raids.parts = dict.fromkeys(SLAVES, tick + 1200)  # they still go together
    raids.seen = tick
    return raids, raids.decide(picture(*theirs, at=left(tiles), tick=tick, **more))


def test_a_new_plan_that_finds_nothing_does_not_call_a_wave_back():
    # so many bowmen that by the reckoning nobody gets there
    wall = [((290, 100), 26)] * 400
    assert raid.Raids()._plan(picture(house(1), foes=wall), 6, left(150)[61], {}) is None
    raids, told = under_way(house(1), foes=wall)
    assert told == dict.fromkeys(SLAVES, 1) and raids.homeward == set()
    assert raids.aims == told and raids.chances == dict.fromkeys(SLAVES, 0.5)


def test_who_gives_up_goes_home_for_good():
    # his house burns and there is nothing else: home, and what goes up meanwhile does not turn them round
    raids, told = under_way(house(1, burns=True))
    assert told == {} and raids.homeward == set(SLAVES)
    new = house(5, corner=(300, 200))
    for tick, tiles in ((1000 + raid.AGAIN, 160), (1000 + 3 * raid.AGAIN, 170)):
        assert raids.decide(picture(house(1, burns=True), new, at=left(tiles), tick=tick)) == {}
    back = picture(house(1, burns=True), new, tick=1000 + 5 * raid.AGAIN)
    assert raids.decide(back) == dict.fromkeys(SLAVES, 5) and raids.homeward == set()


@pytest.mark.parametrize(("kind", "goes_at"), [(MARKET, 1), (raid.CAMP, 1), (GRANARY, 2)])
def test_a_wave_turns_only_for_something_much_better(kind, goes_at):
    # on their way to a market (150): another house beside the way, as good as it or a granary (250) nearer by a third
    first = house(1, MARKET)
    other = house(2, kind, (260 if kind == GRANARY else 296, 130))
    _raids, told = under_way(first, other)
    assert set(told.values()) == {goes_at}


def test_the_house_a_wave_goes_at_is_among_those_she_asks_the_way_to():
    # many others are nearer: without it she would not know that it is still to be reached
    near = [house(10 + n, HUT, (160 + n, 100)) for n in range(raid.CANDIDATES)]
    asked = []

    def ways(start, houses):
        asked.append(set(houses))
        return straight(start, houses)

    under_way(house(1), *near, roads=ways)
    assert 1 in asked[0] and len(asked[0]) == raid.CANDIDATES


def test_a_fire_beside_hers_has_jumped_unless_she_saw_a_slave_at_the_house():
    beside = (300, 108)
    for last_seen, lit, spread in (
        ((299, 101), {GRANARY: 1}, {MARKET: 1}),  # he fell on his way from the one to the other
        ((299, 109), {GRANARY: 1, MARKET: 1}, {}),  # he had come to it
    ):
        raids = raid.Raids()
        raids.goals, raids.out = {61: 1, 62: 2}, {61, 62}
        both = {61: (299, 101), 62: last_seen}
        raids.decide(picture(house(1), house(2, MARKET, beside), at=both, tick=1000))
        burns = house(1, burns=True)
        raids.decide(picture(burns, house(2, MARKET, beside), at={62: last_seen}, tick=1020))
        raids.decide(picture(burns, house(2, MARKET, beside, burns=True), at={}, tick=1080))
        assert (raids.tally["lit"], raids.tally["spread"]) == (lit, spread)


@pytest.mark.parametrize(("health", "stands"), [(100, True), (1, True), (0, False), (-30, False)])
def test_a_house_whose_last_blow_has_fallen_is_no_house_any_more(health, stands):
    columns = ["number", "owner", "type", "x", "y", "fire", "health"]
    rows = [[1, HIS, GRANARY, 300, 100, 0, health]]
    assert bool(raid.houses({"columns": columns, "rows": rows}, [HIS])) is stands
