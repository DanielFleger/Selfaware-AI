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


def lone(number):
    """What kills one of so many slaves where nobody she knows of stands near."""
    return raid.OTHERWISE[0] / number ** raid.OTHERWISE[1]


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


@pytest.mark.parametrize("soon", [True, False])
@pytest.mark.parametrize(
    ("reach", "kind"), [(54, "bow"), (22, "sling"), (11, "sling"), (0, "blade")]
)
def test_each_kind_of_fighter_is_feared_as_far_as_it_was_measured_and_less_among_others(
    reach, kind, soon
):
    middle = 102  # the middle of a square of CELL tiles, for which the danger is reckoned once
    fear = raid.Fear([((middle, middle), reach)])
    rows = raid.RISKS[soon][kind]
    for within, deaths, power in rows:
        tile = (middle + within // raid.CELL * raid.CELL, middle)
        for number in (1, 6):
            expected = lone(number) + deaths / number**power
            assert fear.at(tile, number, soon) == pytest.approx(expected)
    beyond = (middle + (rows[-1][0] // raid.CELL + 1) * raid.CELL, middle)
    assert fear.at(beyond, 1, soon) == pytest.approx(lone(1))


def test_the_fire_beside_a_burning_house_reaches_every_slave_however_many_they_are():
    fear = raid.Fear([], [house(1, burns=True)])
    x, y = THERE
    for number in (1, 6):
        inside = [(x - raid.HEAT, y), (x + 3 + raid.HEAT, y), (x, y + 3 + raid.HEAT)]
        assert [fear.at(tile, number) for tile in inside] == [lone(number) + raid.FIRE] * 3
        outside = [(x - raid.HEAT - 1, y), (x + 4 + raid.HEAT, y), (x, y + 4 + raid.HEAT)]
        assert [fear.at(tile, number) for tile in outside] == [lone(number)] * 3


def test_the_chance_to_light_a_house_falls_with_every_tick_in_danger():
    archer = raid.Fear([((102, 102), BOWMAN)])
    near = (102, 102)
    now, later = (archer.at(near, 1, soon) for soon in (True, False))
    assert now != later
    road = ([near] * 3, [0, raid.SOON, raid.SOON + 100])
    deaths = raid.SOON * now + (100 + raid.LIGHTS) * later
    assert archer.chance(road, 1) == pytest.approx(math.exp(-deaths / 1000))
    # who stands there already has only the lighting before him, and six are safer than one
    there = ([near], [0])
    assert archer.chance(there, 1) == pytest.approx(math.exp(-raid.LIGHTS * now / 1000))
    assert archer.chance(road, 6) > archer.chance(road, 1)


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
    assert planned(house(1), number=0) is None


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
    guards = [((302, 102), BOWMAN)] * 30
    found = planned(house(1), foes=guards)
    assert found.goals == {1: 6} and found.lost > 3
    assert found.gold > found.lost * raid.SLAVE_COSTS
    assert planned(house(1, HUT), foes=guards * 2) is None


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
    net = found.gold - found.lost * raid.SLAVE_COSTS
    assert found.score == pytest.approx(net / (found.ticks + raid.LIGHTS + raid.PAUSE))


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
    assert units == SLAVES and found.first == goals[61]
    assert kinds == {number: one.kind for number, one in enumerate(CLUSTER, 1)}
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
    for later in (1, raid.AGAIN - 1):
        raids.decide(picture(*CLUSTER, at=left(150), tick=500 + later, roads=ways))
    assert len(asked) == 1
    raids.decide(picture(*CLUSTER, at=left(150), tick=500 + raid.AGAIN, roads=ways))
    assert asked[1:] == [(149, 101)]


def test_when_a_house_burns_its_slaves_go_on_to_the_next_one_at_the_same_picture():
    raids = raid.Raids()
    raids.out = set(SLAVES)
    goals = raids.decide(picture(*CLUSTER, at=left(5)))
    his = [nr for nr, goal in goals.items() if goal == 1]
    others = {nr: goal for nr, goal in goals.items() if goal != 1}
    assert his and others
    tiles = {**left(5), **everybody((299, 101), his)}
    raids.decide(picture(*CLUSTER, at=tiles, tick=540))
    burning = (house(1, burns=True), *CLUSTER[1:])
    after = raids.decide(picture(*burning, at=tiles, tick=700))
    assert all(after[nr] in (2, 3) for nr in his)
    assert raids.tally["lit"] == {GRANARY: 1} and raids.tally["spread"] == {}
    # the fire takes the next one, nobody stands at it
    spread = (*burning[:1], house(2, MARKET, (300, 108), burns=True), CLUSTER[2])
    last = raids.decide(picture(*spread, at=tiles, tick=720))
    assert set(last.values()) == {3}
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
    assert raids.decide(picture(two[0], at=beside, tick=again - 1)) == {}
    assert raids.decide(picture(two[0], at=beside, tick=again + raid.AGAIN)) == {61: 1}


def test_a_house_that_was_put_out_is_no_goal_until_it_can_burn_again():
    raids = raid.Raids()
    raids.decide(picture(house(1, burns=True), tick=500))
    put_out = 500 + raid.FIREPROOF
    assert raids.decide(picture(house(1), tick=put_out - 1)) == {}
    assert raids.decide(picture(house(1), tick=put_out + raid.AGAIN)) == dict.fromkeys(SLAVES, 1)


def test_a_squad_on_its_way_turns_to_another_enemy_only_when_nothing_of_the_first_is_left():
    raids = raid.Raids()
    farm = house(1, APPLES)
    assert raids.decide(picture(farm)) == dict.fromkeys(SLAVES, 1)
    # an enemy beside their way has built what costs him more
    near = house(7, GRANARY, (200, 130), owner=OTHER)
    tiles = everybody((180, 100))
    later = picture(farm, near, at=tiles, tick=500 + raid.AGAIN)
    assert raids.decide(later) == dict.fromkeys(SLAVES, 1)
    gone = picture(near, at=tiles, tick=501 + raid.AGAIN)
    assert raids.decide(gone) == dict.fromkeys(SLAVES, 7)


def test_a_squad_turns_to_another_enemy_when_no_way_leads_to_the_first_one_any_more():
    raids = raid.Raids()
    farm, granary = house(1, APPLES), house(7, GRANARY, (200, 130), owner=OTHER)
    raids.decide(picture(farm))

    def walled_in(start, houses):
        return straight(start, {nr: one for nr, one in houses.items() if one.owner != HIS})

    tiles = everybody((180, 100))
    later = picture(farm, granary, at=tiles, tick=500 + raid.AGAIN, roads=walled_in)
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
    seen = picture(*CLUSTER, at={**west, **east}, roads=ways)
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


def test_what_a_new_squad_would_bring_is_reckoned_from_her_keep_and_kept_for_a_while():
    raids = raid.Raids()
    seen = picture(*CLUSTER, at={}, tick=500)
    enemy, gold = raids.offer(seen)
    assert enemy == HIS and gold >= raid.PAYS
    assert raids.offer(picture(at={}, tick=500 + raid.SURVEY - 1)) == (enemy, gold)
    assert raids.offer(picture(at={}, tick=500 + raid.SURVEY)) is None
    # after a load the tick is smaller: reckoned anew
    assert raids.offer(picture(*CLUSTER, at={}, tick=100)) == (enemy, gold)


def test_a_raid_that_costs_him_little_for_each_slave_gets_no_new_ones():
    cheap = picture(house(1, HUT), at={})
    assert raid.Raids().offer(cheap) is None
    assert raid.plan(6, straight(GATHERS, cheap["houses"]), cheap["houses"], raid.Fear([]))
