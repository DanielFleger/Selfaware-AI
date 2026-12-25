"""SamurAI's first brain (ai/brain/growth.py): which building the growth phase asks for, without the game."""

import importlib.util
from pathlib import Path

PATH = Path(__file__).resolve().parent.parent / "ai" / "brain" / "growth.py"
spec = importlib.util.spec_from_file_location("samurai_growth", PATH)
growth = importlib.util.module_from_spec(spec)
spec.loader.exec_module(growth)

HUT, GRANARY, FARM, HOVEL = growth.HUT, growth.GRANARY, growth.APPLE_FARM, growth.HOVEL
COST = {
    HUT: 3,
    GRANARY: 5,
    FARM: 5,
    HOVEL: 6,
}  # source: the game's cost table, read through the bridge on 23.12.2026
TYPES = {
    HUT: 3,
    GRANARY: 19,
    FARM: 32,
    HOVEL: 1,
}  # source: VillageStudio/lib/gebaeude.json, "laufzeit"


def s(
    wood=50,
    population=5,
    housing=10,
    peasants=0,
    open_jobs=0,
    huts=1,
    granaries=1,
    farms=1,
    hovels=0,
):
    have = {HUT: huts, GRANARY: granaries, FARM: farms, HOVEL: hovels}
    return {
        "wood": wood,
        "population": population,
        "housing": housing,
        "peasants": peasants,
        "open_jobs": open_jobs,
        "have": have,
    }


def view(units, buildings):
    you = {"slot": 1, "goods": [0, 50] + [0] * 22, "population": 4, "housing": 10}
    her = {"slot": 2, "goods": [7, 47] + [0] * 22, "population": 3, "housing": 10}
    return {"players": [you, her], "units": units, "buildings": buildings}


def test_wood_comes_first_then_the_granary():
    assert growth.next_build(s(huts=0, granaries=0, farms=0), COST) == HUT
    assert growth.next_build(s(huts=1, granaries=0, farms=0), COST) == GRANARY
    assert growth.next_build(s(huts=0, granaries=0, farms=0, peasants=3), COST) == HUT


def test_a_free_peasant_gets_the_workplace_her_reckoning_names():
    # until 25.12.2026: a hut or an apple farm in turn - 12 huts at tick 1500 with 2 wood in store (team probe 15)
    assert growth.next_build(s(peasants=2), COST, work=FARM) == FARM
    assert growth.next_build(s(peasants=2), COST, work=HUT) == HUT
    assert growth.next_build(s(peasants=2), COST) is None  # it names none: he stays at the fire
    assert growth.next_build(s(peasants=0), COST, work=FARM) is None  # nobody is free


def test_a_peasant_with_an_open_job_is_not_free():
    assert growth.free(s(peasants=3, open_jobs=1)) == 2
    assert growth.next_build(s(peasants=1, open_jobs=1), COST, work=FARM) is None
    assert growth.next_build(s(peasants=2, open_jobs=1), COST, work=FARM) == FARM
    assert growth.next_build(s(peasants=0, open_jobs=2), COST, work=FARM) is None


def test_full_houses_ask_for_a_hovel_before_any_workplace_however_many_peasants_are_free():
    # team probes 21, 22 and 24 (25.12.2026): a hovel only when nobody was free - with 5 to 10 peasants always at
    # her fire she stood at "114 of 114" people for 3000 ticks. Team probe 31: a hovel first only while fewer than
    # eight were free - "42 of 42" for 3000 ticks with up to 23 peasants at her fire, each waiting for an apple farm
    full = {"population": 40, "housing": 40}
    assert growth.next_build(s(**full), COST) == HOVEL
    assert growth.next_build(s(population=41, housing=40), COST) == HOVEL
    for peasants in (1, 7, 8, 23):
        assert growth.next_build(s(peasants=peasants, **full), COST, work=HUT) == HOVEL
    assert growth.next_build(s(peasants=1, open_jobs=1, **full), COST) == HOVEL
    # room is left in her houses: no hovel
    assert growth.next_build(s(population=39, housing=40), COST) is None
    assert growth.next_build(s(population=39, housing=40, peasants=2), COST, work=HUT) == HUT
    assert growth.next_build(s(population=39, housing=40, peasants=2), COST) is None
    # the map has no place for a hovel: the workplace
    assert growth.wanted(s(peasants=1, **full), blocked={HOVEL}, work=HUT) == HUT


def test_without_the_wood_nothing_is_built_and_nothing_cheaper_is_taken_instead():
    assert growth.next_build(s(wood=2, huts=0), COST) is None
    assert growth.next_build(s(wood=3, huts=0), COST) == HUT
    assert growth.next_build(s(wood=4, huts=1, granaries=0), COST) is None
    assert growth.next_build(s(wood=5, population=10, housing=10), COST) is None
    assert growth.next_build(s(wood=6, population=10, housing=10), COST) == HOVEL


def test_the_state_is_read_for_her_place_only():
    got = growth.state(
        view({"1:1": 4, "2:1": 3, "2:55": 1, "1:3": 9}, {"2:3": 1, "1:3": 7, "1:32": 2}), 2, TYPES
    )
    assert got["wood"] == 47 and got["population"] == 3 and got["housing"] == 10
    assert got["peasants"] == 3
    assert got["have"] == {HUT: 1, GRANARY: 0, FARM: 0, HOVEL: 0}
    assert got["open_jobs"] == 1


def test_open_jobs_are_workplaces_minus_the_workers_that_are_there():
    units = {"2:1": 2, "2:3": 1, "2:13": 3}
    got = growth.state(view(units, {"2:3": 3, "2:32": 3, "2:19": 1}), 2, TYPES)
    assert got["open_jobs"] == 2
    more_workers_than_places = growth.state(view({"2:3": 5}, {"2:3": 3, "2:32": 1}), 2, TYPES)
    assert more_workers_than_places["open_jobs"] == 1
    assert growth.state(view({}, {}), 2, TYPES)["open_jobs"] == 0


def test_a_building_the_map_has_no_place_for_is_passed_over():
    # probe 3 on 23.12.2026: she kept asking for an apple farm that had no place, and built nothing else
    # which workplaces the map has a place for her reckoning knows (run.py): a blocked one is not named
    assert growth.next_build(s(huts=0, granaries=0, farms=0), COST, {HUT}) == GRANARY
    assert growth.next_build(s(population=10, housing=10), COST, {HOVEL}) is None
    assert (
        growth.next_build(s(wood=4, peasants=2), COST, {HUT}, work=FARM) is None
    )  # a farm costs 5


def test_an_iron_mine_counts_its_miner_and_its_iron_fetcher():
    # team probe 19 (25.12.2026): the fetchers (unit type 32) were not among the units her count looked at, and every
    # mine read as one worker short for good - "unbesetzte Arbeitsplätze 7" with six mines, all of them staffed
    types = dict(TYPES, **{growth.works.IRON_MINE: 5})
    staffed = growth.state(view({"2:31": 2, "2:32": 2}, {"2:5": 2}), 2, types)
    assert staffed["open_jobs"] == 0
    assert growth.state(view({"2:31": 2, "2:32": 1}, {"2:5": 2}), 2, types)["open_jobs"] == 1


def test_with_full_houses_and_too_little_wood_for_a_hovel_the_workplace_she_can_pay_goes_first():
    # the fifth checker's S10 (25.12.2026): 5 wood, full houses, no gold - no building in 3000 ticks, though an apple
    # farm costs just that
    full = dict(population=10, housing=10, peasants=2)
    assert COST[HOVEL] == 6 and COST[FARM] == 5
    assert growth.next_build(s(wood=5, **full), COST, (), work=FARM) == FARM
    assert growth.next_build(s(wood=6, **full), COST, (), work=FARM) == HOVEL
    assert (
        growth.next_build(s(wood=5, **full), COST, ()) is None
    )  # her reckoning names no workplace
    assert growth.next_build(s(wood=4, **full), COST, (), work=FARM) is None
    # and the hovel goes first however many are free - 24 is what a camp fire holds (team probes 32 to 34)
    crowded = s(wood=6, population=40, housing=40, peasants=24)
    assert growth.wanted(crowded, (), FARM) == HOVEL
