"""Which workplace pays best (ai/brain/works.py): chains, their worth per worker, the pile inside a chain."""

import importlib.util
from pathlib import Path

BRAIN = Path(__file__).resolve().parents[1] / "ai" / "brain"


def load(name):
    spec = importlib.util.spec_from_file_location("samurai_" + name, BRAIN / (name + ".py"))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


works = load("works")
W = works


def offer(code, wood, new=True):
    return {"code": code, "wood": wood, "new": new}


def test_every_workplace_belongs_to_a_chain_and_every_chain_ends_in_the_ware_its_last_workplace_makes():
    in_chains = [code for stages in W.CHAINS.values() for code in stages]
    assert sorted(in_chains) == sorted(W.WORKS)
    for ware, stages in W.CHAINS.items():
        assert W.WORKS[stages[-1]]["makes"] == ware
        assert ware in W.NAMES
    # a workshop takes what the stage before it makes
    for stages in W.CHAINS.values():
        for before, after in zip(stages, stages[1:], strict=False):
            if "from" in W.WORKS[after]:
                assert W.WORKS[after]["from"] == W.WORKS[before]["makes"]


def test_workplaces_that_wait_for_a_worker_are_counted_over_every_kind_of_workplace():
    have = {W.HUT: 3, W.MILL: 1, W.IRON_MINE: 1}
    workers = {3: 2, 15: 1, 31: 2}  # two woodcutters, one of three millers, both miners
    assert W.open_jobs(have, workers) == 1 + 2
    assert W.waiting(have, workers) == {W.HUT: 1, W.MILL: 2}
    assert W.open_jobs({}, {}) == 0
    assert (
        W.open_jobs({W.HUT: 1}, {3: 5}) == 0
    )  # more workers than places never counts below nothing


def test_the_people_of_a_chain_are_the_workers_of_all_its_workplaces():
    have = {W.WHEAT_FARM: 2, W.MILL: 1, W.BAKERY: 1}
    assert W.staffed(W.BREAD, have, {11: 2, 15: 3, 16: 1}) == 6
    assert W.staffed(W.BREAD, have, {11: 1, 15: 9}) == 1 + 3  # never more than the workplaces hold
    assert W.staffed(W.IRON, have, {31: 2}) == 0


def test_a_chain_begins_with_its_source():
    assert W.stage(W.BREAD, {}, {}) == W.WHEAT_FARM
    assert W.stage(W.FRUIT, {W.APPLE_FARM: 4}, {W.FRUIT: 50}) == W.APPLE_FARM
    assert W.stage(W.BOWS, {}, {W.WOOD: 50}) == W.FLETCHER


def test_a_workshop_comes_where_its_input_lies_the_first_at_once_another_while_the_pile_grows():
    # Daniel 10.11.2026, of ale: "Brauerei, wenn Hopfen im Lager ist"
    farm = {W.WHEAT_FARM: 1}
    assert W.stage(W.BREAD, farm, {W.WHEAT: 0}) == W.WHEAT_FARM
    assert W.stage(W.BREAD, farm, {W.WHEAT: 2}) == W.MILL
    milled = dict(farm, **{W.MILL: 1})
    assert W.stage(W.BREAD, milled, {W.WHEAT: 2}) == W.WHEAT_FARM  # the mill keeps up
    assert W.stage(W.BREAD, milled, {W.WHEAT: 6}, rising=[W.WHEAT]) == W.MILL
    assert W.stage(W.BREAD, milled, {W.WHEAT: 6, W.FLOUR: 1}, rising=[W.WHEAT]) == W.BAKERY
    baked = dict(milled, **{W.BAKERY: 1})
    assert W.stage(W.BREAD, baked, {W.FLOUR: 3}) == W.WHEAT_FARM
    assert W.stage(W.BREAD, baked, {W.FLOUR: 3}, rising=[W.FLOUR]) == W.BAKERY
    assert W.stage(W.ALE, {W.HOP_FARM: 1}, {W.HOPS: 1}) == W.BREWERY


def test_a_quarry_gets_its_ox_tethers_before_the_next_quarry():
    per = W.OXEN_PER_QUARRY
    assert W.stage(W.STONE, {}, {}) == W.QUARRY
    assert W.stage(W.STONE, {W.QUARRY: 1}, {}) == W.OX_TETHER
    assert W.stage(W.STONE, {W.QUARRY: 1, W.OX_TETHER: per - 1}, {}) == W.OX_TETHER
    assert W.stage(W.STONE, {W.QUARRY: 1, W.OX_TETHER: per}, {}) == W.QUARRY


def test_the_worth_of_a_chain_is_the_gold_of_its_ware_per_worker():
    assert W.worth(12, 4.0, 2) == 24.0  # twelve apples at four gold from two farmers
    assert W.worth(0, 23.0, 2) == 0.0
    assert W.worth(12, 4.0, 0) is None


def test_a_free_peasant_goes_to_the_chain_whose_workers_bring_most():
    offers = {W.WOOD: offer(W.HUT, 3, False), W.FRUIT: offer(W.APPLE_FARM, 5, False)}
    offers[W.IRON] = offer(W.IRON_MINE, 20, False)
    worths = {W.WOOD: 9.0, W.FRUIT: 40.0, W.IRON: 110.0}
    assert W.choose(offers, worths, wood=50) == (W.IRON_MINE, W.IRON, "worth")
    assert W.choose(offers, (worths | {W.IRON: 1.0}), wood=50) == (
        W.APPLE_FARM,
        W.FRUIT,
        "worth",
    )
    assert W.choose({}, worths, wood=50) is None


def test_a_chain_she_has_no_number_for_is_tried_once_her_food_first_then_what_lies_in_the_ground():
    offers = {W.WOOD: offer(W.HUT, 3, False), W.BREAD: offer(W.WHEAT_FARM, 15)}
    offers[W.IRON] = offer(W.IRON_MINE, 20)
    worths = {W.WOOD: 9.0}
    # she has a number for no food: a chain of food goes first, her people eat
    assert W.choose(offers, worths, wood=50) == (W.WHEAT_FARM, W.BREAD, "trial")
    # the wheat farm stands and no wheat lies there yet: the bread chain waits for its pile, the next chain is tried
    tried = offers | {W.BREAD: offer(W.WHEAT_FARM, 15, False)}
    assert W.choose(tried, worths, wood=50) == (W.IRON_MINE, W.IRON, "trial")
    # with wheat in her store the pile names the mill, which she has not tried yet: still her food first
    piled = tried | {W.BREAD: offer(W.MILL, 20)}
    assert W.choose(piled, worths, wood=50) == (W.MILL, W.BREAD, "trial")
    # once she has a number for a food, what lies in the map's ground goes before the mill
    fed = {**worths, W.FRUIT: 5.0}
    assert W.choose(piled, fed, wood=50) == (W.IRON_MINE, W.IRON, "trial")
    assert W.choose((piled | {W.IRON: offer(W.IRON_MINE, 20, False)}), fed, wood=50) == (
        W.MILL,
        W.BREAD,
        "trial",
    )
    # every trial is under way: the chain she knows
    waiting = {W.WOOD: offer(W.HUT, 3, False), W.BREAD: offer(W.WHEAT_FARM, 15, False)}
    assert W.choose(waiting, worths, wood=50) == (W.HUT, W.WOOD, "worth")
    assert W.choose({W.BREAD: offer(W.WHEAT_FARM, 15, False)}, {}, wood=50) is None


def test_a_woodcutter_comes_instead_while_his_wood_is_worth_more_at_the_market_than_a_worker_of_that_chain():
    # Daniel 24.12.2026: "kostenrechnen". Team probe 17 (25.12.2026): a hut whenever wood was short - 59 huts on one
    # place, and by her own record 1 to 2.5 pieces a woodcutter a month from the 13th hut on
    offers = {W.WOOD: offer(W.HUT, 3, False), W.IRON: offer(W.IRON_MINE, 20, False)}
    worths = {W.WOOD: 9.0, W.IRON: 30.0}
    assert W.choose(offers, worths, wood=20) == (
        W.IRON_MINE,
        W.IRON,
        "worth",
    )  # her own wood is enough
    # she would have to buy the wood for the mine, and what a woodcutter saves her is at least what a miner brings
    hut, mine = (W.HUT, W.WOOD, "wood"), (W.IRON_MINE, W.IRON, "worth")
    assert W.choose(offers, worths, wood=40, own=19, dear={W.WOOD: 30.0}) == hut
    # his wood is worth less than that: she buys it (her starter), and the miner earns it
    assert W.choose(offers, worths, wood=40, own=19, dear={W.WOOD: 29.9}) == mine
    # no gold to buy with: a hut when it pays, else she waits for the wood of the huts she has
    assert W.choose(offers, worths, wood=19, dear={W.WOOD: 30.0}) == hut
    assert W.choose(offers, worths, wood=19, dear={W.WOOD: 29.9}) is None
    assert (
        W.choose(offers, worths, wood=19) is None
    )  # no market, no number: nothing says a hut pays
    assert W.choose(offers, worths, wood=2, dear={W.WOOD: 99.0}) is None  # not even a hut
    lone = {W.IRON: offer(W.IRON_MINE, 20, False)}
    assert W.choose(lone, worths, wood=19, dear={W.WOOD: 99.0}) is None  # no tree has room
    # a chain she tries is not put off for a hut: she wants its number
    tried = {W.WOOD: offer(W.HUT, 3, False), W.IRON: offer(W.IRON_MINE, 20)}
    assert W.choose(tried, {W.WOOD: 9.0}, wood=40, own=19, dear={W.WOOD: 99.0}) == (
        W.IRON_MINE,
        W.IRON,
        "trial",
    )


def test_while_her_people_eat_more_than_she_has_her_best_chain_of_food_comes_first():
    offers = {W.FRUIT: offer(W.APPLE_FARM, 5, False), W.BREAD: offer(W.WHEAT_FARM, 15, False)}
    offers[W.IRON] = offer(W.IRON_MINE, 20, False)
    worths = {W.FRUIT: 40.0, W.BREAD: 60.0, W.IRON: 110.0}
    assert W.choose(offers, worths, wood=50, hungry=True) == (W.WHEAT_FARM, W.BREAD, "food")
    assert W.choose(offers, worths, wood=50) == (W.IRON_MINE, W.IRON, "worth")
    # hungry and no place for food: the best of what there is
    assert W.choose({W.IRON: offers[W.IRON]}, worths, wood=50, hungry=True) == (
        W.IRON_MINE,
        W.IRON,
        "worth",
    )
    # both food chains stand and wait for their first pile: nothing to add to them, so the best of the others
    assert W.choose(offers, {W.IRON: 110.0}, wood=50, hungry=True) == (W.IRON_MINE, W.IRON, "worth")
    # a food chain she does not know is tried when she is hungry, the cheapest first
    fresh = {W.FRUIT: offer(W.APPLE_FARM, 5), W.BREAD: offer(W.WHEAT_FARM, 15)}
    assert W.choose(fresh, {}, wood=50, hungry=True) == (W.APPLE_FARM, W.FRUIT, "food")
    # hungry and short of the wood for the farm: no hut is put before her food, whatever a woodcutter is worth
    short = dict(offers, **{})
    short[W.WOOD] = offer(W.HUT, 3, False)
    assert W.choose(short, worths, wood=4, hungry=True, dear={W.WOOD: 999.0}) is None
    assert W.choose(short, worths, wood=40, own=4, hungry=True, dear={W.WOOD: 999.0}) == (
        W.WHEAT_FARM,
        W.BREAD,
        "food",
    )


def test_a_trial_begins_only_with_wood_to_spare_and_every_workplace_of_it_is_built_once():
    # team probe 16 (25.12.2026): every chain under trial and nothing known - her peasants waited for numbers, 26
    # people at tick 20000 instead of 92. Team probe 17: one trial at a time - a wheat farm held every other trial
    # back for 7000 ticks
    offers = {W.FRUIT: offer(W.APPLE_FARM, 5, False), W.BREAD: offer(W.WHEAT_FARM, 15)}
    offers[W.ALE] = offer(W.HOP_FARM, 15)
    worths = {W.FRUIT: 12.8}
    # wood for the trial and for a workplace of the best chain she knows, or the trial waits
    assert W.choose(offers, worths, wood=19) == (W.APPLE_FARM, W.FRUIT, "worth")
    assert W.choose(offers, worths, wood=20) == (W.WHEAT_FARM, W.BREAD, "trial")
    # the wheat farm stands and waits for its first corn: the next chain is tried, then what she knows
    begun = offers | {W.BREAD: offer(W.WHEAT_FARM, 15, False)}
    assert W.choose(begun, worths, wood=50, trying=[W.BREAD]) == (W.HOP_FARM, W.ALE, "trial")
    both = begun | {W.ALE: offer(W.HOP_FARM, 15, False)}
    assert W.choose(both, worths, wood=50, trying=[W.BREAD, W.ALE]) == (
        W.APPLE_FARM,
        W.FRUIT,
        "worth",
    )
    # its pile has reached the mill: a trial that is under way goes on before anything else, whatever wood is left
    piled = both | {W.BREAD: offer(W.MILL, 20)}
    assert W.choose(piled, worths, wood=20, trying=[W.BREAD, W.ALE]) == (W.MILL, W.BREAD, "trial")
    # one new chain a game month (her starter says when): in a month that has had its trial, what she knows
    assert W.choose(offers, worths, wood=50, trial=False) == (W.APPLE_FARM, W.FRUIT, "worth")
    # a trial that is under way goes on in any month
    going = W.choose(piled, worths, wood=20, trying=[W.BREAD, W.ALE], trial=False)
    assert going == (W.MILL, W.BREAD, "trial")
    # and while she knows no chain at all, a new one is begun whenever a peasant is free
    assert W.choose(offers, {}, wood=50, trial=False) == (W.WHEAT_FARM, W.BREAD, "trial")


def test_an_iron_mine_is_staffed_by_a_miner_and_an_iron_fetcher():
    # team probe 18 (25.12.2026): 13 mines with 13 units of type 31 and 13 of type 32. While she counted the miners
    # alone, every mine was a workplace short of a worker for good - and a peasant of hers was held back for each
    have = {W.IRON_MINE: 2}
    assert W.open_jobs(have, {31: 2, 32: 2}) == 0
    assert W.open_jobs(have, {31: 2, 32: 1}) == 1
    assert W.open_jobs(have, {}) == 4
    assert W.staffed(W.IRON, have, {31: 2, 32: 1}) == 3
    assert (
        W.at_work(W.HUT, {3: 5, 32: 9}) == 5
    )  # a workplace with one kind of worker counts that kind alone


def test_for_the_hungry_only_a_workplace_that_feeds_them_soon_comes_first():
    # with her apple farms held back she built six wheat farms "against hunger" by tick 5000, and no mill (team probe
    # 19, 25.12.2026)
    wheat, bakery = {W.BREAD: offer(W.WHEAT_FARM, 15, False)}, {W.BREAD: offer(W.BAKERY, 10)}
    apples = {W.FRUIT: offer(W.APPLE_FARM, 5, False)}
    assert W.feeds_soon(apples, {}) == {W.FRUIT}  # a farm whose harvest they eat
    assert W.feeds_soon(wheat, {}) == set()  # a wheat farm alone feeds nobody
    assert W.feeds_soon(wheat, {W.WHEAT_FARM: 3, W.MILL: 1}) == set()
    assert W.feeds_soon(bakery, {W.MILL: 1}) == {W.BREAD}  # the workshop that bakes
    assert W.feeds_soon(wheat, {W.BAKERY: 1}) == {W.BREAD}  # more corn for bakers who stand
    assert W.feeds_soon({W.IRON: offer(W.IRON_MINE, 20)}, {}) == set()
    # she is hungry and only a wheat farm is on offer as food: it does not come before what her reckoning names
    offers = dict(wheat, **{})
    offers[W.IRON] = offer(W.IRON_MINE, 20, False)
    worths = {W.BREAD: 60.0, W.IRON: 30.0}
    hungry = {"wood": 50, "hungry": True}
    assert W.choose(offers, worths, **hungry) == (W.WHEAT_FARM, W.BREAD, "food")
    assert W.choose(offers, worths, feeding=set(), **hungry) == (W.WHEAT_FARM, W.BREAD, "worth")
    assert W.choose(offers, {W.BREAD: 1.0, W.IRON: 30.0}, feeding=set(), **hungry) == (
        W.IRON_MINE,
        W.IRON,
        "worth",
    )


def test_a_chain_is_whole_only_when_every_workplace_of_it_has_somebody_at_work():
    # the fourth checker's Q4 (25.12.2026): a hop farm without a brewery cannot bring ale yet
    hop_farmer, brewer = W.WORKS[W.HOP_FARM]["worker"], W.WORKS[W.BREWERY]["worker"]
    assert not W.complete(W.ALE, {hop_farmer: 1}) and W.complete(W.ALE, {hop_farmer: 1, brewer: 1})
    quarry, ox = W.WORKS[W.QUARRY]["worker"], W.WORKS[W.OX_TETHER]["worker"]
    assert not W.complete(W.STONE, {quarry: 3}) and W.complete(W.STONE, {quarry: 3, ox: 1})
    assert W.complete(W.WOOD, {W.WORKS[W.HUT]["worker"]: 1}) and not W.complete(W.WOOD, {})


def test_the_first_new_chain_she_has_the_wood_for_is_tried_when_the_very_first_one_is_too_dear():
    # the seventh checker's U14: a quarry at the head of the order, 15 to 24 wood - and no trial at all
    offers = {
        works.STONE: {"code": works.QUARRY, "wood": 20, "new": True},
        works.SPEARS: {"code": works.POLETURNER, "wood": 10, "new": True},
        works.FRUIT: {"code": works.APPLE_FARM, "wood": 5, "new": False},
    }
    worths, prices = {works.FRUIT: 5.0}, {works.STONE: 7.0, works.SPEARS: 10.0}
    assert works.choose(offers, worths, 25, dearest=prices)[1:] == (works.STONE, "trial")
    assert works.choose(offers, worths, 24, dearest=prices)[1:] == (works.SPEARS, "trial")
    assert works.choose(offers, worths, 14, dearest=prices)[1:] == (works.FRUIT, "worth")


def test_a_round_is_the_work_the_ways_to_the_wood_and_the_way_to_the_armoury():
    # the hand test of 26.12.2026 (hand1_ergebnis.txt): 5 to 6 tiles to the wood, 5 to the armoury - 1,900 ticks a round
    # of crossbows, 1,950 of bows
    assert abs(W.round_ticks(W.CROSSBOWS, (5.5, 5)) - 1900) <= 50
    # each piece of wood is a way of its own: one for a spear, two for a bow, three for a crossbow
    for ware, pieces in ((W.SPEARS, 1), (W.BOWS, 2), (W.CROSSBOWS, 3)):
        beside = W.round_ticks(ware, (0, 0))
        assert W.round_ticks(ware, (10, 0)) - beside == pieces * 2 * 10 * W.A_TILE
        assert W.round_ticks(ware, (0, 10)) - beside == 2 * 10 * W.A_TILE


def test_what_a_workshop_brings_at_its_place_is_its_pieces_less_their_wood():
    # beside the stockpile a crossbow at 30 gold leaves 45 - 12 a round of 1,875 ticks
    near = W.by_place(W.CROSSBOWS, (5.5, 5), 30, 4, 800)
    assert round(near, 1) == round(33 * 800 / 1875, 1)
    # farther away it brings less, at dearer wood too
    assert W.by_place(W.CROSSBOWS, (15, 15), 30, 4, 800) < near / 1.8
    assert W.by_place(W.CROSSBOWS, (5.5, 5), 30, 1, 800) > near


def test_stone_and_iron_do_not_wait_for_a_month_without_another_trial():
    offers = {
        W.FRUIT: {"code": W.APPLE_FARM, "wood": 5, "new": False},
        W.STONE: {"code": W.QUARRY, "wood": 20, "new": True},
        W.IRON: {"code": W.IRON_MINE, "wood": 20, "new": True},
        W.SPEARS: {"code": W.POLETURNER, "wood": 10, "new": True},
    }
    worths = {W.FRUIT: 9.0}
    assert W.choose(offers, worths, wood=50, trial=False)[1:] in (
        (W.STONE, "trial"),
        (W.IRON, "trial"),
    )
    # a chain that needs nothing of the map waits for it as before
    left = {ware: offers[ware] for ware in (W.FRUIT, W.SPEARS)}
    assert W.choose(left, worths, wood=50, trial=False)[1:] == (W.FRUIT, "worth")
