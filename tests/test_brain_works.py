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


def test_a_chain_she_has_no_number_for_is_tried_once_the_cheapest_first():
    offers = {W.WOOD: offer(W.HUT, 3, False), W.BREAD: offer(W.WHEAT_FARM, 15)}
    offers[W.IRON] = offer(W.IRON_MINE, 20)
    worths = {W.WOOD: 9.0}
    assert W.choose(offers, worths, wood=50) == (W.WHEAT_FARM, W.BREAD, "trial")
    # the wheat farm stands and no wheat lies there yet: the bread chain waits for its pile, the next chain is tried
    tried = offers | {W.BREAD: offer(W.WHEAT_FARM, 15, False)}
    assert W.choose(tried, worths, wood=50) == (W.IRON_MINE, W.IRON, "trial")
    # with wheat in her store the pile names the mill, which she has not tried yet
    piled = tried | {W.BREAD: offer(W.MILL, 20)}
    assert W.choose(piled, worths, wood=50) == (
        W.IRON_MINE,
        W.IRON,
        "trial",
    )  # 20 and 20: the ware's number decides
    assert W.choose((piled | {W.IRON: offer(W.IRON_MINE, 20, False)}), worths, wood=50) == (
        W.MILL,
        W.BREAD,
        "trial",
    )
    # every trial is under way: the chain she knows
    waiting = {W.WOOD: offer(W.HUT, 3, False), W.BREAD: offer(W.WHEAT_FARM, 15, False)}
    assert W.choose(waiting, worths, wood=50) == (W.HUT, W.WOOD, "worth")
    assert W.choose({W.BREAD: offer(W.WHEAT_FARM, 15, False)}, {}, wood=50) is None


def test_when_the_workplace_she_wants_costs_more_wood_than_she_has_a_woodcutter_comes_first():
    offers = {W.WOOD: offer(W.HUT, 3, False), W.IRON: offer(W.IRON_MINE, 20, False)}
    worths = {W.WOOD: 9.0, W.IRON: 110.0}
    assert W.choose(offers, worths, wood=19) == (W.HUT, W.WOOD, "wood")
    assert W.choose(offers, worths, wood=20) == (W.IRON_MINE, W.IRON, "worth")
    assert W.choose(offers, worths, wood=2) is None  # not even a hut: she waits
    assert (
        W.choose({W.IRON: offer(W.IRON_MINE, 20, False)}, worths, wood=19) is None
    )  # no tree has room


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
    # hungry and short of the wood for the farm: a woodcutter first, as for any other workplace
    short = dict(offers, **{})
    short[W.WOOD] = offer(W.HUT, 3, False)
    assert W.choose(short, worths, wood=4, hungry=True) == (W.HUT, W.WOOD, "wood")


def test_only_one_chain_is_under_trial_at_a_time_and_her_peasants_go_to_what_she_knows_meanwhile():
    # team probe 16 (25.12.2026): with every chain under trial at once her peasants waited for numbers - 26 people at
    # tick 20000 instead of 92
    offers = {W.FRUIT: offer(W.APPLE_FARM, 5, False), W.BREAD: offer(W.WHEAT_FARM, 15)}
    offers[W.ALE] = offer(W.HOP_FARM, 15)
    worths = {W.FRUIT: 12.8}
    assert W.choose(offers, worths, wood=50) == (
        W.WHEAT_FARM,
        W.BREAD,
        "trial",
    )  # no trial under way: one begins
    begun = offers | {W.BREAD: offer(W.WHEAT_FARM, 15, False)}
    assert W.choose(begun, worths, wood=50, trying=[W.BREAD]) == (W.APPLE_FARM, W.FRUIT, "worth")
    # its pile has reached the mill: the trial goes on before anything else
    piled = offers | {W.BREAD: offer(W.MILL, 20)}
    assert W.choose(piled, worths, wood=50, trying=[W.BREAD]) == (W.MILL, W.BREAD, "trial")
    # a new trial begins only with wood for it and for a workplace of the best chain she knows
    assert W.choose(offers, worths, wood=19) == (W.APPLE_FARM, W.FRUIT, "worth")
    assert W.choose(offers, worths, wood=20) == (W.WHEAT_FARM, W.BREAD, "trial")
    # while she knows no chain at all, several are tried side by side
    assert W.choose(begun, {}, wood=50, trying=[W.BREAD]) == (W.HOP_FARM, W.ALE, "trial")
