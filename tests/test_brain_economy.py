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
ME = 3
# what stands in a castle whose opening is whole but for its mercenary post, by building type, and who works there
OPENING = {19: 1, 26: 1, 1: 4, 3: 10, 32: 7}
STAFF = {"%d:3" % ME: 10, "%d:13" % ME: 7}
IDLE = dict(STAFF, **{"%d:1" % ME: 2})


def build(
    people=30,
    wood=50,
    buildings=None,
    blocked=(),
    units=None,
    at_the_fire=None,
    work=growth.APPLE_FARM,
    approaching=None,
    means=None,
):
    """What she builds next on place 3 with all of her opening but the post, nobody idle and room for more people.
    `at_the_fire` is what the list of units shows of her peasants; None: she has no list. `work` is the workplace
    her reckoning names for a free peasant (ai/brain/works.py). `approaching`: the men of each enemy who come at
    her. `means`: what she has for fighters (run.py)."""
    have = OPENING if buildings is None else buildings
    her = {"slot": ME, "goods": [0, wood] + [0] * 22, "population": people, "housing": people + 8}
    you = {"slot": 1, "goods": [0, 999] + [0] * 22, "population": 99, "housing": 99}
    tables = {
        "units": STAFF if units is None else units,
        "buildings": {"%d:%d" % (ME, kind): number for kind, number in have.items()} or [],
    }
    s = {"population": people, "wood": wood, "buildings": have, "waiting_peasants": at_the_fire}
    s["approaching"], s["means"] = approaching, means
    reckoned = economy.counted(s, dict(tables, players=[you, her]), ME, TYPES)
    return economy.next_build(s, reckoned, COST, blocked, work)


def test_the_post_closes_her_opening_and_she_never_builds_a_second_one():
    assert build() == POST
    whole = {**OPENING, 8: 1}
    assert (
        build(buildings=whole) is None and build(buildings=whole, units=IDLE) == growth.APPLE_FARM
    )
    assert (
        build(buildings={**OPENING, 32: 6}) == growth.APPLE_FARM
    )  # a farm of hers is still missing


def test_with_gold_for_fighters_the_post_comes_as_soon_as_her_market_stands():
    # whether the first who come to her fire are raised or go to work she can only choose once it stands
    fresh, rich = {19: 1, 26: 1}, {"gold": 60}
    assert build(people=2, buildings=fresh, means=rich) == POST
    assert build(people=2, buildings={**fresh, 8: 1}, means=rich) == growth.HOVEL
    assert build(people=2, buildings=fresh, means={"gold": 0}) == growth.HOVEL
    assert build(people=2, buildings=fresh, means=rich, blocked={POST}) == growth.HOVEL
    # before that it would take the wood of the market, and with it all the wood her gold can buy
    assert build(people=2, buildings={19: 1}, means=rich) == MARKET


def test_while_the_wood_for_the_post_is_missing_she_waits_for_it():
    assert build(wood=COST[POST] - 1, units=IDLE) is None
    assert build(wood=COST[POST], units=IDLE) == POST


def test_a_post_the_map_has_no_place_for_is_passed_over():
    assert build(blocked={POST}, units=IDLE) == growth.APPLE_FARM


def test_while_an_army_comes_at_her_the_post_goes_before_everything_else():
    # without a post she can recruit nobody
    assert build(people=4, buildings={}, approaching={1: 5}) == POST
    assert build(people=4, buildings={}, approaching={1: 0}) == growth.GRANARY
    assert build(people=4, buildings={}, approaching={1: 5}, wood=COST[POST] - 1) == growth.GRANARY
    assert build(people=4, buildings={}, approaching={1: 5}, blocked={POST}) == growth.GRANARY
    assert build(people=4, buildings={8: 1}, approaching={1: 5}) == growth.GRANARY


def test_a_fresh_castle_begins_as_her_opening_says():
    assert build(people=1, buildings={}) == growth.GRANARY
    assert build(people=1, buildings={19: 1}) == MARKET
    assert build(people=1, buildings={19: 1, 26: 1}) == growth.HOVEL


def test_empty_tables_that_arrive_as_lists_are_read_as_empty():
    assert build(people=4, buildings={}, units=[]) == growth.GRANARY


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


def test_a_hundred_people_eat_sixteen_units_a_month_at_normal_rations_and_a_computer_players_sixty_percent_of_that():
    # 100 x 3 a tick, one unit per 15000, 800 ticks (shc-lexicon popularity_rules.json). A computer player's people
    # add 1.8 a head in place of 3 (the game's code, 00458ad0: "(iVar2 * 0xb4) / 100" replaces "iVar2 * 3") - until
    # 25.12.2026 that was read as 180 % of a human's (the sixth checker's T9)
    assert round(economy.eaten_a_month(100, economy.NORMAL), 1) == 16.0
    assert round(economy.eaten_a_month(100, economy.NORMAL, economy.AI_FOOD_PERCENT), 1) == 9.6
    assert economy.eaten_a_month(100, 3) == 1.5 * economy.eaten_a_month(100, economy.NORMAL)
    assert economy.eaten_a_month(100, economy.DOUBLE) == 2 * economy.eaten_a_month(
        100, economy.NORMAL
    )
    assert economy.eaten_a_month(100, 0) == 0


def test_her_peasants_are_the_ones_at_the_camp_fire_when_she_has_the_list_of_units():
    # the lists of team probes 5 and 7 (24.12.2026): the eye also counts the peasants who have just come and still
    # stand at her keep, and the ones on their way to a workplace; with them she built workplaces and asked for
    # recruits she had no free people for
    counted_by_the_eye = dict(STAFF, **{"%d:1" % ME: 4})
    castle = {"buildings": {**OPENING, 8: 1}, "units": counted_by_the_eye}
    assert build(**castle) == growth.APPLE_FARM  # without the list: the eye's 4
    assert build(at_the_fire=0, **castle) is None
    assert build(at_the_fire=1, **castle) == growth.APPLE_FARM


def sold(buildings, built_with=None, **castle):
    s = {"buildings": buildings, "population": 10, "fruit": 0, "food": 0, "wood": 0}
    return economy.surplus(dict(s, **castle), COST, built_with)


def test_without_a_market_she_has_nothing_to_sell():
    assert sold({}, built_with=0, fruit=500, food=500, wood=500) == []


def test_food_beyond_thirty_pieces_is_for_sale():
    # Daniel 25.12.2026: sell what lies beyond some thirty - a granary the enemy tears down loses no costly food, and the gold
    # is a cushion. Until then she kept what her people eat in a month at double rations
    fruit, kept = economy.FRUIT_WARE, economy.FOOD_KEPT
    assert kept == 30
    assert sold({26: 1}, fruit=35, food=35) == [(fruit, 35, kept)]
    assert sold({26: 1}, fruit=34, food=34) == []  # a lot less would leave 29
    assert sold({26: 1}, fruit=4, food=50) == []  # less than a lot of fruit: the rest is other food
    assert sold({26: 1}, fruit=11, food=60) == [(fruit, 11, kept)]
    # how many people she has does not move that number
    assert sold({26: 1}, fruit=35, food=35, population=300) == [(fruit, 35, kept)]


def test_wood_is_sold_only_beyond_the_most_she_built_with_in_a_month():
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
    assert economy.surplus(plenty, COST) == [(bread, 25, economy.FOOD_KEPT)]
    assert economy.surplus(dict(castle, food=40, goods={bread: 15, fruit: 25}), COST) == [
        (fruit, 25, economy.FOOD_KEPT)
    ]
    assert (
        economy.surplus(dict(castle, food=34, goods={bread: 17, fruit: 17}), COST) == []
    )  # a lot would leave 29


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


# --- one reckoning for rations, ale and tax (25.12.2026, backlog #375) -------------------------------------------
# The game's rules, shc-lexicon popularity_rules.json: rations none to double give -8, -4, 0, +4, +8 a month; ale
# for all +8; the tax levels 3 to 11 give +1 and take 2, 4, 6, 8, 12, 16, 20, 24. A month's tax is (level - 1) x
# people x 0.2 gold; a head eats 0.16 pieces of food a month at normal rations. The whole table:
# Documents/DD-Berichte/SAI/SAI_2026-12-25_plan-bier-beliebtheit.html

APPLE = 4.0  # source: shc-lexicon goods.json - the market pays 20 gold for five pieces of any food


def household_of(
    rations=economy.DOUBLE, ale=0.0, people=150, popularity=100, food=500, rest=0.0, bonus=0.0
):
    """A picture with the parts of her popularity as the game shows them at that ration level."""
    food_part = economy.RATION_CHANGE[rations] / 100 + bonus
    return {
        "population": people,
        "popularity": popularity,
        "rations": rations,
        "food": food,
        "food_part": food_part,
        "ale": ale,
        "weekly_change_without_tax": rest + food_part + ale,
    }


PLENTY = 10_000  # pieces of food her farms brought in the month: every ration level is open


def test_the_game_s_rules_for_ale_and_tax_as_she_holds_them():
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
    assert economy.RATION_CHANGE == (-200, -100, 0, 100, 200)
    assert round(economy.eaten_a_month(100, economy.NORMAL, economy.HELD_FOOD_PERCENT), 2) == 16.0
    assert round(economy.drunk_a_month(), 3) == 0.139  # an inn pours a barrel in 7.2 game months


@pytest.mark.parametrize("stands", range(5))
def test_without_ale_double_rations_and_tax_level_seven_leave_most(stands):
    # the table: -0.08 gold a head and month - the tax about pays for the food. From every level she comes there
    level, tax, gold, by = economy.household(household_of(stands), True, APPLE, made=PLENTY)
    assert by == "gold"
    assert (level, tax) == (economy.DOUBLE, 7)
    assert round(gold, 1) == round(-0.08 * 150, 1)


@pytest.mark.parametrize("stands", range(5))
def test_with_ale_for_all_normal_rations_and_tax_level_seven_leave_most(stands):
    # the table: +0.56 gold a head and month (Daniel 25.12.2026: tax at minus 8, normal rations, ale at plus 8)
    level, tax, gold, _by = economy.household(
        household_of(stands, ale=2.0), True, APPLE, made=PLENTY
    )
    assert (level, tax) == (economy.NORMAL, 7)
    assert round(gold, 1) == round(0.56 * 150, 1)


@pytest.mark.parametrize(
    "ale, taxes",
    [
        (0.0, [None, None, 3, 5, 7]),  # without ale nothing holds below normal rations
        (2.0, [3, 5, 7, 8, 9]),
    ],
)
def test_the_tax_level_each_ration_level_carries(ale, taxes):
    s = household_of(economy.NORMAL, ale=ale)
    for level, wanted in enumerate(taxes):
        spare = economy.carried(s, level, ale)
        tax = economy.tax_level(dict(s, weekly_change_without_tax=spare), True)
        holds = spare + economy.TAX_CHANGE[tax] / 100 >= 0
        assert (tax if holds else None) == wanted


def test_she_goes_up_only_to_a_level_her_farms_feed():
    people = 150
    normal, extra = (economy.eaten_a_month(people, level, 100) for level in (economy.NORMAL, 3))
    s = household_of(economy.NORMAL)
    # her farms brought what her people eat at normal rations and one piece less than extra rations take
    assert economy.household(s, True, APPLE, made=extra - 1)[:2] == (economy.NORMAL, 3)
    assert economy.household(s, True, APPLE, made=extra)[:2] == (3, 5)
    # down is always open: double rations stand, her farms no longer feed them - and less than normal is worth less
    assert economy.household(household_of(economy.DOUBLE), True, APPLE, made=normal)[:2] == (
        economy.DOUBLE,
        7,
    )


def test_without_a_month_behind_her_the_level_stays_and_one_below_normal_goes_to_normal():
    assert economy.household(household_of(3), True, APPLE)[:2] == (3, 5)
    assert economy.household(household_of(0), True, APPLE)[0] == economy.NORMAL
    assert economy.household(household_of(1, ale=2.0), True, APPLE)[0] == economy.NORMAL


def test_food_she_cannot_sell_costs_her_nothing_to_eat():
    # no market: with ale for all the double rations stay and carry tax level 9
    assert economy.household(household_of(economy.DOUBLE, ale=2.0), True, 0, made=PLENTY)[:2] == (
        economy.DOUBLE,
        9,
    )


def test_while_her_popularity_has_to_climb_she_takes_the_level_that_gains_most():
    low = household_of(economy.NORMAL, ale=2.0, popularity=80)
    assert economy.household(low, True, APPLE, made=PLENTY)[:2] == (economy.DOUBLE, economy.NO_TAX)
    # a castle that no longer grows takes its tax at any popularity (tax_level): there the gold decides
    assert economy.household(low, False, APPLE, made=PLENTY)[:2] == (economy.NORMAL, 7)


def test_when_no_level_holds_her_popularity_she_takes_the_one_that_loses_least():
    crowded = household_of(economy.NORMAL, rest=-5.0)
    assert economy.household(crowded, True, APPLE, made=PLENTY)[:2] == (
        economy.DOUBLE,
        economy.NO_TAX,
    )


def test_the_bonus_for_several_kinds_of_food_stays_except_without_rations():
    s = household_of(economy.NORMAL, bonus=0.5)
    assert economy.carried(s, economy.DOUBLE, 0) == 2.5
    assert economy.carried(s, 1, 0) == -0.5
    assert economy.carried(s, 0, 0) == -2.0  # the game gives none then
    assert economy.carried(s, economy.NORMAL, 2.0) == 2.5


def test_with_an_empty_granary_every_ration_level_reads_the_same():
    empty = dict(
        household_of(economy.DOUBLE), food=0, food_part=-2.0, weekly_change_without_tax=-2.0
    )
    assert {economy.carried(empty, level, 0) for level in range(5)} == {-2.0}


def test_what_her_inns_give_now_is_not_counted_twice():
    # her five inns work: their two points are in her weekly gain, and the reckoning for "with ale" names them itself
    s = household_of(economy.NORMAL, ale=2.0)
    assert economy.carried(s, economy.NORMAL, 2.0) == 2.0
    assert economy.carried(s, economy.NORMAL, 0.0) == 0.0


WORKER, BARREL = (
    7.8,
    20.0,
)  # an apple farmer by her books of 25.12.2026; a barrel at the market (goods.json)


def test_she_builds_as_many_inns_as_leave_most_gold():
    # 150 people: five inns cover all. Ale is worth 0.64 gold a head and month (96), five innkeepers and their ale
    # cost 5 x (7.8 + 2.78) = 52.9: all five
    s = household_of(economy.DOUBLE)
    assert economy.inns_that_pay(s, 0, True, APPLE, WORKER, BARREL, made=PLENTY) == 5
    assert economy.inns_that_pay(s, 3, True, APPLE, WORKER, BARREL, made=PLENTY) == 2
    # 20 people: one inn covers them, 12.8 gold against 10.6
    assert (
        economy.inns_that_pay(household_of(people=20), 0, True, APPLE, WORKER, BARREL, made=PLENTY)
        == 1
    )
    # an innkeeper who would bring more elsewhere than the ale is worth: none
    assert economy.inns_that_pay(s, 0, True, APPLE, 25.0, BARREL, made=PLENTY) == 0
    # dear ale: none either
    assert economy.inns_that_pay(s, 0, True, APPLE, WORKER, 200.0, made=PLENTY) == 0


def test_inns_that_stand_and_cover_everybody_leave_nothing_more_to_gain():
    covered = household_of(economy.NORMAL, ale=2.0)
    assert economy.inns_that_pay(covered, 5, True, APPLE, WORKER, BARREL, made=PLENTY) == 0


def test_no_inn_while_her_popularity_has_to_climb():
    # no tax then, and the rations are for the climb: an inn brings no gold
    low = household_of(economy.NORMAL, popularity=80)
    assert economy.inns_that_pay(low, 0, True, APPLE, WORKER, BARREL, made=PLENTY) == 0
    # also when innkeeper and ale cost her nothing: of numbers that leave the same she takes the smallest
    assert economy.inns_that_pay(low, 0, True, APPLE, 0.0, 0.0, made=PLENTY) == 0


def test_the_steps_of_coverage_are_coarse_one_inn_for_many_people_brings_nothing_alone():
    # 150 people: one inn covers 20 % - no step; her reckoning looks at every number and takes five at once
    s = household_of(economy.DOUBLE)
    gain = economy.household(s, True, APPLE, ale=economy.ale_gain(1, 150) / 100, made=PLENTY)[2]
    assert gain == economy.household(s, True, APPLE, made=PLENTY)[2]


@pytest.mark.parametrize(
    "value, buy, brews",
    [
        (
            0.6,
            20.0,
            False,
        ),  # the base game: her barrels at 20 gold make her chain worth 1.2 a worker, apples bring 7.8
        (0.6, 100.0, False),  # 6 gold a worker
        (0.6, 200.0, True),  # dear ale as in a mod: 12 gold a worker
        (4.0, 20.0, True),  # a chain that brings 8 gold a worker at the market's price to buy
    ],
)
def test_she_brews_when_a_barrel_of_her_own_costs_less_than_one_from_the_market(value, buy, brews):
    assert economy.brews(value, 10.0, buy, WORKER, monthly=0.7, chain=2) is brews


def test_without_a_number_for_her_own_ale_she_tries_it_once_the_market_costs_more_than_two_workers():
    # five inns pour 0.69 barrels a month: 13.9 gold at the market, two workers bring 15.6 elsewhere - she buys
    assert not economy.brews(
        None, 10.0, BARREL, WORKER, monthly=5 * economy.drunk_a_month(), chain=2
    )
    # seven inns: 19.4 gold
    assert economy.brews(None, 10.0, BARREL, WORKER, monthly=7 * economy.drunk_a_month(), chain=2)


def test_without_a_market_price_she_can_only_brew():
    assert economy.brews(0.6, 10.0, 0, WORKER, monthly=0.7, chain=2)
    assert economy.brews(None, 10.0, None, WORKER, monthly=0.0, chain=2)


def test_the_cheapest_food_the_market_sells_is_what_she_buys_for_an_empty_granary():
    w = economy.works
    assert (
        economy.cheapest_food({w.BREAD: 8.0, w.FRUIT: 8.0}) == w.FRUIT
    )  # the same price: what she grows
    assert economy.cheapest_food({w.BREAD: 6.0, w.FRUIT: 8.0}) == w.BREAD
    assert economy.cheapest_food({w.WOOD: 4.0}) is None


def test_of_two_levels_that_leave_the_same_gold_she_keeps_the_one_that_stands():
    # no market, and so much else that lifts her popularity that every ration level carries the highest tax
    s = household_of(economy.NORMAL, rest=10.0)
    assert economy.household(s, False, 0, made=PLENTY)[:2] == (economy.NORMAL, 11)
    assert economy.household(household_of(3, rest=10.0), False, 0, made=PLENTY)[0] == 3


def test_no_rations_are_open_whatever_her_books_say_her_farms_brought():
    # a harvest reckoned below nothing (a stock that fell by more than her people ate): "none" stays open, so that
    # the reckoning always has a level to name. Found 25.12.2026 by the random inputs of the sixth checker's script
    s = household_of(economy.NORMAL)
    s["food"] = 0
    level, tax, gold, by = economy.household(s, True, APPLE, made=-5)
    assert level == 0
    assert economy.inns_that_pay(s, 0, True, APPLE, 5.0, 20.0, made=-5) >= 0


def test_sub50_small_castle_buys_extra_or_double_rations_to_escape_pop4_stall():
    # OpenSHC only auto-resets popularity when pop <= 3; at pop=4 with popularity=25 and zero farm harvest,
    # normal rations give 0/wk so popularity never reaches 50 unless bought extra/double rations lift it.
    stalled_empty = dict(
        household_of(economy.NORMAL, popularity=25.0, people=4),
        food=0,
        food_part=-2.0,
        weekly_change_without_tax=-2.0,
    )
    level, tax, _, by = economy.household(stalled_empty, True, APPLE, made=0.0, buy=8.0, gold=120.0)
    assert level == economy.DOUBLE
    assert tax == economy.NO_TAX
    assert by == "popularity"

    # Also when 5 apples sit in the granary at normal rations (0/wk net) while popularity < 50
    stalled_fed = dict(
        household_of(economy.NORMAL, popularity=25.0, people=4),
        food=5,
        food_part=0.0,
        weekly_change_without_tax=0.0,
    )
    level2, tax2, _, _ = economy.household(stalled_fed, True, APPLE, made=0.0, buy=8.0, gold=120.0)
    assert level2 == economy.DOUBLE
    assert tax2 == economy.NO_TAX

    # Above 50 popularity, normal buying cap (<= NORMAL) stays intact
    healthy = dict(
        household_of(economy.NORMAL, popularity=60.0, people=4),
        food=5,
        food_part=0.0,
        weekly_change_without_tax=0.0,
    )
    level3, _, _, _ = economy.household(healthy, True, APPLE, made=0.0, buy=8.0, gold=120.0)
    assert level3 <= economy.NORMAL


def test_sub50_recovery_requires_discrete_5_piece_market_lot_affordability():
    # OpenSHC `ProcessBuyOrSell.cpp:17` buys in discrete 5-unit lots (`LOT = 5`).
    # At pop=4, DOUBLE rations need 1.28 apples/mo (fractional cost 10.24g at buy=8), but 1 market
    # lot of 5 apples actually costs 40g -> gold=15 MUST NOT select unaffordable EXTRA/DOUBLE rations,
    # while gold=40 (1 full lot affordable) DOES select DOUBLE rations.
    stalled_empty = dict(
        household_of(economy.NORMAL, popularity=36.0, people=4),
        food=0,
        food_part=-2.0,
        weekly_change_without_tax=-2.0,
    )
    level_poor, _, _, _ = economy.household(
        stalled_empty, True, APPLE, made=0.0, buy=8.0, gold=15.0
    )
    assert level_poor <= economy.NORMAL

    level_lot, tax_lot, _, by_lot = economy.household(
        stalled_empty, True, APPLE, made=0.0, buy=8.0, gold=40.0
    )
    assert level_lot == economy.DOUBLE
    assert tax_lot == economy.NO_TAX
    assert by_lot == "popularity"

    # Same lot affordability guard when granary holds 5 apples (0/wk net at NORMAL)
    stalled_fed = dict(
        household_of(economy.NORMAL, popularity=36.0, people=4),
        food=5,
        food_part=0.0,
        weekly_change_without_tax=0.0,
    )
    level_fed_poor, _, _, _ = economy.household(
        stalled_fed, True, APPLE, made=0.0, buy=8.0, gold=15.0
    )
    assert level_fed_poor == economy.NORMAL

    level_fed_lot, _, _, _ = economy.household(
        stalled_fed, True, APPLE, made=0.0, buy=8.0, gold=40.0
    )
    assert level_fed_lot == economy.DOUBLE

    # Multi-lot boundary at pop=20: EXTRA needs 4.8 apples (1 lot = 40g), DOUBLE needs 6.4 (2 lots = 80g)
    stalled_20 = dict(
        household_of(economy.NORMAL, popularity=36.0, people=20),
        food=0,
        food_part=-2.0,
        weekly_change_without_tax=-2.0,
    )
    assert economy.household(stalled_20, True, APPLE, made=0.0, buy=8.0, gold=40.0)[0] == 3
    assert (
        economy.household(stalled_20, True, APPLE, made=0.0, buy=8.0, gold=80.0)[0]
        == economy.DOUBLE
    )


def test_household_enforces_whole_lot_affordability_for_normal_and_half_rations():
    """Astra P1: OpenSHC ProcessBuyOrSell.cpp:16-23 buys in whole 5-piece lots (LOT = 5)
    for EVERY purchased ration level, including NORMAL (level == 2) and HALF (level == 1)."""
    # Exact Astra fixture: population=4, food=0, popularity=36, gold=15, buy=8
    # 1 lot costs 5 * 8 = 40g > 15g -> NORMAL (and HALF/EXTRA/DOUBLE) MUST NOT be selected!
    stalled = dict(
        household_of(economy.NORMAL, popularity=36.0, people=4),
        food=0,
        food_part=-2.0,
        weekly_change_without_tax=-2.0,
    )
    level_15, _, _, _ = economy.household(stalled, True, APPLE, made=0.0, buy=8.0, gold=15.0)
    assert level_15 == 0
    level_39, _, _, _ = economy.household(stalled, True, APPLE, made=0.0, buy=8.0, gold=39.0)
    assert level_39 == 0

    # Non-sub50 castle (popularity=80) also requires 1 whole lot (40g) before buying NORMAL rations
    healthy_empty = dict(
        household_of(economy.NORMAL, popularity=80.0, people=4),
        food=0,
        food_part=-2.0,
        weekly_change_without_tax=-2.0,
    )
    assert economy.household(healthy_empty, True, APPLE, made=0.0, buy=8.0, gold=15.0)[0] == 0
    assert economy.household(healthy_empty, True, APPLE, made=0.0, buy=8.0, gold=39.0)[0] == 0
    assert (
        economy.household(healthy_empty, True, APPLE, made=0.0, buy=8.0, gold=40.0)[0]
        == economy.NORMAL
    )
