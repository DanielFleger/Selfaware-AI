"""SamurAI's economy (ai/brain/economy.py): the next building with the mercenary post, and the tax level."""

import importlib.util
from pathlib import Path

import pytest

PATH = Path(__file__).resolve().parent.parent / "ai" / "brain" / "economy.py"
spec = importlib.util.spec_from_file_location("samurai_economy", PATH)
economy = importlib.util.module_from_spec(spec)
spec.loader.exec_module(economy)

growth, POST, MARKET = economy.growth, economy.POST, economy.MARKET
TYPES = {
    growth.HUT: 3,
    growth.GRANARY: 19,
    growth.APPLE_FARM: 32,
    growth.HOVEL: 1,
    POST: 8,
    MARKET: 26,
}  # source: VillageStudio/lib/gebaeude.json, "laufzeit"
COST = {
    growth.HUT: 3,
    growth.GRANARY: 5,
    growth.APPLE_FARM: 5,
    growth.HOVEL: 6,
    POST: 10,
    MARKET: 5,
}  # source: the game's cost table, read 23.12.2026; post and market read in team probe 9 of 24.12.2026
ENOUGH = economy.POST_AFTER_PEOPLE
ME = 3


def build(
    people=ENOUGH,
    wood=50,
    buildings=None,
    blocked=(),
    units=None,
    at_the_fire=None,
    work=growth.APPLE_FARM,
):
    """What she builds next on place 3 with one hut and one granary, nobody idle and room for more people.
    `at_the_fire` is what the list of units shows of her peasants; None: she has no list. `work` is the workplace
    her reckoning names for a free peasant (ai/brain/works.py)."""
    have = {3: 1, 19: 1} if buildings is None else buildings
    her = {"slot": ME, "goods": [0, wood] + [0] * 22, "population": people, "housing": people + 8}
    you = {"slot": 1, "goods": [0, 999] + [0] * 22, "population": 99, "housing": 99}
    tables = {
        "units": {"%d:3" % ME: 1} if units is None else units,
        "buildings": {"%d:%d" % (ME, kind): number for kind, number in have.items()} or [],
    }
    s = {"population": people, "wood": wood, "buildings": have, "waiting_peasants": at_the_fire}
    reckoned = economy.counted(s, dict(tables, players=[you, her]), ME, TYPES)
    return economy.next_build(s, reckoned, COST, blocked, work)


def test_she_builds_the_post_as_soon_as_she_has_the_people_and_the_wood():
    assert build() == POST
    assert build(people=ENOUGH - 1) is None
    assert build(wood=COST[POST]) == POST


def test_while_the_wood_for_the_post_is_missing_she_goes_on_growing():
    idle = {"%d:3" % ME: 1, "%d:1" % ME: 2}
    assert build(wood=COST[POST] - 1, units=idle) == growth.APPLE_FARM


def test_she_never_builds_a_second_post_and_after_the_post_comes_one_market():
    assert build(buildings={3: 1, 19: 1, 8: 1}) == MARKET
    assert build(buildings={3: 1, 19: 1, 8: 1, 26: 1}) is None
    assert build(buildings={3: 1, 19: 1, 8: 1}, wood=COST[MARKET] - 1) is None


def test_the_market_waits_for_the_post():
    # with wood for the market but not for the post she goes on growing: the post is what she needs first
    idle = {"%d:3" % ME: 1, "%d:1" % ME: 2}
    assert build(wood=COST[POST] - 1, units=idle) == growth.APPLE_FARM
    assert (
        build(blocked={POST}) == MARKET
    )  # a post the map has no place for does not hold the market up


def test_a_post_the_map_has_no_place_for_is_passed_over():
    idle = {"%d:3" % ME: 1, "%d:1" % ME: 2}
    assert build(blocked={POST, MARKET}, units=idle) == growth.APPLE_FARM


def test_before_she_has_the_people_the_growth_phase_decides_as_before():
    assert build(people=4, buildings={}) == growth.HUT
    assert build(people=4, buildings={3: 1}) == growth.GRANARY


def test_empty_tables_that_arrive_as_lists_are_read_as_empty():
    assert build(people=4, buildings={}, units=[]) == growth.HUT


def tax(popularity, change=0.0, growing=True):
    """Her tax level while her castle grows, or after it has stopped growing."""
    return economy.tax_level(
        {"popularity": popularity, "weekly_change_without_tax": change}, growing
    )


@pytest.mark.parametrize(
    "popularity, change, level",
    [
        (100.0, 0.0, 3),  # nothing to spare: no tax (it reads +0.25 a week)
        (100.0, 0.5, 4),  # level 4 costs 0.5
        (100.0, 0.49, 3),
        (100.0, 2.0, 7),  # double rations pay for level 7
        (100.0, 6.0, 11),
        (100.0, 50.0, 11),  # there is no level above 11
        (95.0, 2.0, 7),  # the top speed of arrivals begins at 95
        (94.9, 2.0, 3),  # below it her popularity shall climb back first
        (60.0, 6.0, 3),
    ],
)
def test_while_she_grows_the_tax_is_the_highest_her_other_gains_pay_for(popularity, change, level):
    assert tax(popularity, change) == level


@pytest.mark.parametrize("popularity, change", [(100.0, -1.0), (20.0, -5.0), (100.0, -0.25)])
@pytest.mark.parametrize("growing", [True, False])
def test_when_her_popularity_falls_anyway_she_never_pays_her_people(popularity, change, growing):
    assert tax(popularity, change, growing) >= economy.NO_TAX


@pytest.mark.parametrize(
    "popularity, change, level",
    [
        (100.0, 0.0, 4),  # room above fifty: low taxes (ai/catalog/tactics.json eco.tax_low_first)
        (50.5, 0.0, 4),  # a week of low taxes costs half a point: 50 is left
        (50.4, 0.0, 3),  # one week would take her below fifty, and people would leave
        (60.0, -11.0, 3),  # she loses elsewhere already
        (100.0, 2.0, 7),  # what her other gains pay for is more than low taxes: that stays
        (60.0, 2.0, 7),  # nobody comes any more: the top speed of arrivals does not count now
    ],
)
def test_when_she_has_stopped_growing_she_takes_at_least_low_taxes_while_there_is_room_above_fifty(
    popularity, change, level
):
    assert tax(popularity, change, growing=False) == level


def rations(level, food, grown, people=100):
    return economy.ration_level({"rations": level, "food": food, "population": people}, grown)


def test_a_hundred_people_eat_twenty_nine_units_a_month_at_normal_rations_reckoned_as_a_computer_players():
    # 100 x 3 a tick, x 1.8 for a computer player, one unit per 15000, 800 ticks (shc-lexicon popularity_rules.json)
    assert round(economy.eaten_a_month(100, economy.NORMAL), 1) == 28.8
    assert economy.eaten_a_month(100, 3) == 1.5 * economy.eaten_a_month(100, economy.NORMAL)
    assert economy.eaten_a_month(100, economy.DOUBLE) == 2 * economy.eaten_a_month(
        100, economy.NORMAL
    )
    assert economy.eaten_a_month(100, 0) == 0


@pytest.mark.parametrize(
    "level, food, grown, wanted",
    [
        (
            2,
            44,
            15,
            3,
        ),  # grown by what extra rations eat more (14.4), and 44 units hold a month of them (43.2)
        (2, 44, 14, 2),  # grown by less than that: the higher level would eat her stock up
        (2, 43, 15, 2),  # one unit short of a month
        (2, 500, 0, 2),  # a stock that does not grow is not eaten up
        (2, 500, -3, 2),
        (3, 58, 15, 4),  # and one step further the month after (57.6)
        (3, 58, 14, 3),
        (4, 900, 50, 4),  # double is the top
        (4, 57, -1, 3),  # shrinking and no longer a month of double rations: one step down
        (4, 58, -1, 4),  # shrinking, but it still holds a month
        (3, 10, -1, 2),
        (2, 0, -9, 2),  # below normal she never goes
        (0, 0, None, 2),  # what the game left at none is set back
        (1, 500, 20, 2),
        (4, 0, None, 4),  # no month behind her: what stands stays
    ],
)
def test_her_ration_level_for_the_month_that_begins(level, food, grown, wanted):
    assert rations(level, food, grown) == wanted


def test_her_peasants_are_the_ones_at_the_camp_fire_when_she_has_the_list_of_units():
    # the lists of team probes 5 and 7 (24.12.2026): the eye also counts the peasants who have just come and still
    # stand at her keep, and the ones on their way to a workplace; with them she built workplaces and asked for
    # recruits she had no free people for
    counted_by_the_eye = {"%d:3" % ME: 1, "%d:1" % ME: 4}
    assert (
        build(wood=COST[POST] - 1, units=counted_by_the_eye) == growth.APPLE_FARM
    )  # without the list: the eye's 4
    assert build(wood=COST[POST] - 1, units=counted_by_the_eye, at_the_fire=0) is None
    assert build(wood=COST[POST] - 1, units=counted_by_the_eye, at_the_fire=1) == growth.APPLE_FARM


def sold(buildings, built_with=None, **castle):
    s = {"buildings": buildings, "population": 10, "fruit": 0, "food": 0, "wood": 0}
    return economy.surplus(dict(s, **castle), COST, built_with)


def test_without_a_market_she_has_nothing_to_sell():
    assert sold({}, built_with=0, fruit=500, food=500, wood=500) == []


def test_fruit_beyond_a_month_of_double_rations_is_for_sale():
    # ten people eat 5.76 units a month at double rations, reckoned as a computer player's: she keeps 6
    fruit = economy.FRUIT_WARE
    assert sold({26: 1}, fruit=11, food=11) == [(fruit, 11, 6)]
    assert sold({26: 1}, fruit=10, food=10) == []  # a lot less would leave 5
    assert sold({26: 1}, fruit=4, food=50) == []  # less than a lot of fruit: the rest is other food
    assert sold({26: 1}, fruit=11, food=30) == [(fruit, 11, 6)]


def test_wood_is_sold_only_beyond_what_she_built_with_in_the_month_before():
    # team probe 9 (24.12.2026): with only her dearest building kept she sold 30 of her start wood and then built
    # nothing for 2000 ticks
    wood, dearest = economy.WOOD_WARE, max(COST.values())
    assert sold({26: 1}, wood=500) == []  # no month of this match behind her: no wood is sold
    assert sold({26: 1}, built_with=0, wood=dearest + 5) == [(wood, dearest + 5, dearest)]
    assert sold({26: 1}, built_with=0, wood=dearest + 4) == []
    assert sold({26: 1}, built_with=60, wood=69) == []  # from a stock of 50 on a sale takes ten
    assert sold({26: 1}, built_with=60, wood=70) == [(wood, 70, 60)]


def test_a_sale_takes_more_pieces_from_a_bigger_stock():
    # shc-lexicon buildings/marketplace.json (the market's code); only lots of five were seen in vanilla so far
    assert [economy.lot(stock) for stock in (3, 5, 49, 50, 99, 100, 199, 200, 900)] == [
        3,
        5,
        5,
        10,
        10,
        20,
        20,
        50,
        50,
    ]


def test_of_her_food_the_kind_she_has_most_of_is_sold_first():
    bread, fruit = economy.works.BREAD, economy.works.FRUIT
    castle = {"buildings": {26: 1}, "population": 10, "wood": 0}
    plenty = dict(castle, food=40, goods={bread: 25, fruit: 15})
    assert economy.surplus(plenty, COST) == [(bread, 25, 6)]
    assert economy.surplus(dict(castle, food=40, goods={bread: 15, fruit: 25}), COST) == [
        (fruit, 25, 6)
    ]
    assert (
        economy.surplus(dict(castle, food=10, goods={bread: 5, fruit: 5}), COST) == []
    )  # a lot would leave 5


def test_stone_iron_weapons_and_ale_are_for_sale_lot_by_lot_beyond_what_she_keeps():
    w = economy.works
    castle = {"buildings": {26: 1}, "population": 10, "wood": 0, "food": 0}
    goods = {
        w.STONE: 12,
        w.IRON: 5,
        w.BOWS: 4,
        w.SPEARS: 7,
        w.ALE: 0,
        w.WHEAT: 30,
        w.FLOUR: 30,
        w.HOPS: 30,
    }
    assert economy.surplus(dict(castle, goods=goods), COST) == [
        (w.STONE, 12, 0),
        (w.IRON, 5, 0),
        (w.SPEARS, 7, 0),
    ]  # fewer than five bows are no lot; wheat, flour and hops are worked up, not sold
    kept = economy.surplus(dict(castle, goods=goods), COST, keep={w.STONE: 8})
    assert (w.STONE, 12, 8) not in kept and [ware for ware, _stock, _kept in kept] == [
        w.IRON,
        w.SPEARS,
    ]
    assert economy.surplus(dict(castle, goods=dict(goods, **{})), COST, keep={w.STONE: 7})[0] == (
        w.STONE,
        12,
        7,
    )


def test_an_inn_pays_when_the_tax_its_ale_carries_brings_more_than_its_innkeeper_would():
    # the game's rules (shc-lexicon popularity_rules.json): a working inn covers 30 people; 25, 50, 75 and 100 % of her
    # people covered give 50, 100, 150 and 200 hundredths a week; a month's tax is (level - 1) x population x 0.2 gold
    assert [economy.ale_gain(inns, 60) for inns in (0, 1, 2, 3)] == [0, 100, 200, 200]
    assert (
        economy.ale_gain(1, 100) == 50
        and economy.ale_gain(1, 200) == 0
        and economy.ale_gain(3, 0) == 0
    )
    assert (
        economy.tax_gold(7, 100) == 120
        and economy.tax_gold(3, 100) == 0
        and economy.tax_gold(2, 100) == 0
    )
    # 60 people who gain two points a week carry level 7 (72 gold a month); with one inn level 8 (84), with two level
    # 9 (96): 12 gold a month for each innkeeper
    s = {"population": 60, "popularity": 100, "weekly_change_without_tax": 2.0, "ale": 0}
    assert economy.inn_pays(s, 0, worker=11.9) and not economy.inn_pays(s, 0, worker=12.1)
    one = dict(
        s, weekly_change_without_tax=3.0, ale=1.0
    )  # her first inn works: its point is in her weekly gain
    assert economy.inn_pays(one, 1, worker=11.9) and not economy.inn_pays(one, 1, worker=12.1)
    full = dict(s, weekly_change_without_tax=4.0, ale=2.0)
    assert not economy.inn_pays(full, 2, worker=0)  # everybody is covered: nothing more to gain
    # the steps are coarse: with 100 people one inn covers 30 % (50 hundredths - no tax level more), two cover 60 %
    # (100 - one level more: 20 gold a month for two innkeepers)
    big = dict(s, population=100)
    assert economy.inn_pays(big, 0, worker=9.9) and not economy.inn_pays(big, 0, worker=10.1)
    # while her popularity is below the top speed of arrivals she takes no tax at all: an inn brings no gold then
    assert not economy.inn_pays(dict(s, popularity=80), 0, worker=0)


def test_what_her_inns_give_now_is_not_counted_twice_when_she_reckons_another_one():
    # 60 people; her one inn works, and its point a week is all she gains: tax level 5. A second inn would carry level
    # 7: 24 gold a month more. Counted twice, her first inn's point would put her at level 7 already and the second
    # inn would bring 12
    one = {"population": 60, "popularity": 100, "weekly_change_without_tax": 1.0, "ale": 1.0}
    assert economy.inn_pays(one, 1, worker=20.0) and not economy.inn_pays(one, 1, worker=24.1)
