"""SamurAI's first brain (ai/brain/growth.py): which building the growth phase asks for, without the game."""

import importlib.util
from pathlib import Path

PATH = Path(__file__).resolve().parent.parent / "ai" / "brain" / "growth.py"
spec = importlib.util.spec_from_file_location("samurai_growth", PATH)
growth = importlib.util.module_from_spec(spec)
spec.loader.exec_module(growth)

HUT, GRANARY, FARM, HOVEL = growth.HUT, growth.GRANARY, growth.APPLE_FARM, growth.HOVEL
MARKET, POST = growth.MARKET, growth.POST
COST = {
    HUT: 3,
    GRANARY: 5,
    FARM: 5,
    HOVEL: 6,
    MARKET: 5,
    POST: 10,
}  # source: the base game's cost table (shc-lexicon buildings/*.json, "cost.game"), the first four also read through
# the bridge on 23.12.2026
TYPES = {
    HUT: 3,
    GRANARY: 19,
    FARM: 32,
    HOVEL: 1,
}  # source: VillageStudio/lib/gebaeude.json, "laufzeit"
START_WOOD = 100  # source: Daniel's matches of 25.12.2026 - the wood a castle starts with (startwaren_ankunft.txt)


def s(
    wood=50,
    population=20,
    housing=42,
    peasants=0,
    open_jobs=0,
    huts=10,
    granaries=1,
    farms=7,
    hovels=4,
    markets=1,
    posts=1,
):
    """A castle whose opening stands, unless a test takes something away."""
    have = {HUT: huts, GRANARY: granaries, FARM: farms, HOVEL: hovels, MARKET: markets, POST: posts}
    return {
        "wood": wood,
        "population": population,
        "housing": housing,
        "peasants": peasants,
        "open_jobs": open_jobs,
        "have": have,
    }


BARE = dict(huts=0, granaries=0, farms=0, hovels=0, markets=0, posts=0)
FRESH = dict(
    BARE, population=0, housing=10
)  # the first tick of a match: a keep, and nobody has come yet


def view(units, buildings):
    you = {"slot": 1, "goods": [0, 50] + [0] * 22, "population": 4, "housing": 10}
    her = {"slot": 2, "goods": [7, 47] + [0] * 22, "population": 3, "housing": 10}
    return {"players": [you, her], "units": units, "buildings": buildings}


def orders(state, blocked=(), work=None):
    """Everything she asks for one after the other, each order counted in, while nobody comes."""
    asked = []
    while len(asked) < 60:  # a list that never ends would hang here
        code = growth.next_build(dict(state, wood=1000), COST, blocked, work)
        if code is None:
            return asked
        asked.append(code)
        state = growth.counted_in(state, code)
    raise AssertionError("she never stops asking: %s" % asked)


def test_the_opening_comes_in_daniels_order_and_takes_99_of_the_100_wood_of_the_start():
    asked = orders(s(**FRESH))
    assert asked == [GRANARY, MARKET] + [HOVEL] * 4 + [HUT] * 10 + [FARM] * 7 + [POST]
    assert sum(COST[code] for code in asked if code != POST) == START_WOOD - 1


def test_the_opening_goes_on_from_what_stands():
    # she comes into a match that is under way: only what is missing
    assert orders(s(huts=8, farms=6, hovels=3, posts=0, housing=34)) == [
        HOVEL,
        HUT,
        HUT,
        FARM,
        POST,
    ]
    assert orders(s()) == []


def test_a_castle_that_has_outgrown_the_opening_is_not_measured_by_it():
    grown = dict(population=43, housing=80, huts=2, farms=0, hovels=8)
    assert growth.OPENING_PEOPLE == 42
    assert orders(s(**grown)) == []
    assert orders(s(**dict(grown, population=42))) == [HUT] * 8 + [FARM] * 7
    # the granary, the market and the post she needs at any size
    assert orders(s(granaries=0, markets=0, posts=0, **grown)) == [GRANARY, MARKET, POST]


def test_the_farms_she_held_back_for_the_trees_of_her_first_group_stay_due_when_her_castle_has_grown():
    # ai/run.py, orchard: half of the farms of her opening wait until the trees of the other half are ripe
    grown = dict(population=60, housing=80, huts=10, farms=growth.FIRST_GROUP, hovels=8)
    assert growth.FIRST_GROUP == 4
    assert orders(s(**grown)) == []
    assert orders(dict(s(**grown), farms_owed=True)) == [FARM] * 3
    # and a farm the map has no place for is passed over like any other building
    assert orders(dict(s(**grown), farms_owed=True), blocked=(FARM,)) == []


def played(until, stands_after, ticks_a_peasant=50):
    """Free room in her houses at every tick of a castle that has all the wood it asks for: a peasant comes every so
    many ticks while there is room, and what she orders stands so many ticks later. The room she has ordered and not
    seen yet counts in for her next order, as in her starter."""
    state, coming, free = s(**FRESH), [], []
    for tick in range(until):
        for due, code in [order for order in coming if order[0] <= tick]:
            coming.remove((due, code))
            state = growth.counted_in(state, code)
        seen = state
        for _due, code in coming:
            seen = growth.counted_in(seen, code)
        code = growth.next_build(dict(seen, wood=1000), COST)
        if code:
            coming.append((tick + stands_after, code))
        if tick and tick % ticks_a_peasant == 0 and state["population"] < state["housing"]:
            state = dict(state, population=state["population"] + 1)
        free.append(state["housing"] - state["population"])
    return free, state


def test_her_houses_are_never_full_in_the_first_2500_ticks():
    # 25.12.2026, Daniel's three matches: 10 of 10 from tick 500 on, and full again before every further hovel. A
    # peasant every 50 ticks is the game's top speed. Of 820 orders of hers that noon 797 stood within 110 ticks, the
    # slowest after 200 (auftrag_gegen_liste.txt)
    free, state = played(until=2500, stands_after=110)
    assert min(free) > 0
    assert state["population"] == 49  # one every 50 ticks from tick 50 on
    free, state = played(until=2500, stands_after=200)
    assert state["population"] == 49  # nobody was turned away with the slowest order either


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


def test_little_room_asks_for_a_hovel_before_any_workplace_however_many_peasants_are_free():
    # team probes 21, 22 and 24 (25.12.2026): a hovel only when nobody was free - with 5 to 10 peasants always at
    # her fire she stood at "114 of 114" people for 3000 ticks. Team probe 31: a hovel first only while fewer than
    # eight were free - "42 of 42" for 3000 ticks with up to 23 peasants at her fire, each waiting for an apple farm.
    # That noon in Daniel's matches: only once her houses were full - and nobody came until the hovel stood
    full = {"population": 50, "housing": 50}
    assert growth.next_build(s(**full), COST) == HOVEL
    assert growth.next_build(s(population=51, housing=50), COST) == HOVEL
    for peasants in (1, 7, 8, 23):
        assert growth.next_build(s(peasants=peasants, **full), COST, work=HUT) == HOVEL
    assert growth.next_build(s(peasants=1, open_jobs=1, **full), COST) == HOVEL
    # fewer than five places are free: a hovel; five: none
    assert growth.next_build(s(population=46, housing=50), COST) == HOVEL
    assert growth.next_build(s(population=45, housing=50), COST) is None
    assert growth.next_build(s(population=45, housing=50, peasants=2), COST, work=HUT) == HUT
    # the map has no place for a hovel: the workplace
    assert growth.wanted(s(peasants=1, **full), blocked={HOVEL}, work=HUT) == HUT


def test_without_the_wood_nothing_is_built_and_nothing_cheaper_is_taken_instead():
    assert growth.next_build(s(wood=4, **FRESH), COST) is None  # nobody has come yet: the wood does
    assert growth.next_build(s(wood=5, **FRESH), COST) == GRANARY
    assert growth.next_build(s(wood=5, population=50, housing=50), COST) is None
    assert growth.next_build(s(wood=6, population=50, housing=50), COST) == HOVEL
    assert growth.next_build(s(wood=9, posts=0), COST) is None
    assert growth.next_build(s(wood=10, posts=0), COST) == POST


def test_with_a_peasant_idle_no_hut_and_no_wood_for_her_next_building_a_hut_goes_first():
    # else that wood may never come: no market, no tree felled, 4 wood in her store
    stuck = dict(FRESH, population=3, peasants=2)
    assert growth.next_build(s(wood=4, **stuck), COST) == HUT
    assert growth.next_build(s(wood=2, **stuck), COST) is None
    assert growth.next_build(s(wood=5, **stuck), COST) == GRANARY
    assert growth.next_build(s(wood=4, **stuck), COST, {HUT}) is None
    assert growth.next_build(s(wood=4, open_jobs=2, **stuck), COST) is None  # nobody is idle
    assert (
        growth.next_build(s(wood=4, **dict(stuck, huts=1)), COST) is None
    )  # one hut fells trees already


def test_a_building_that_stands_is_counted_in_with_its_wood_its_people_and_its_room():
    before = s(open_jobs=1)
    mine = growth.works.IRON_MINE
    assert growth.counted_in(before, mine)["open_jobs"] == 3  # a miner and his iron fetcher
    assert growth.counted_in(before, mine)["have"][mine] == 1
    assert growth.counted_in(before, HOVEL)["housing"] == before["housing"] + 8
    assert growth.counted_in(before, HOVEL)["open_jobs"] == 1
    assert growth.counted_in(before, growth.works.WELL)["open_jobs"] == 2  # its fire watch
    assert before["have"][HOVEL] == 4 and mine not in before["have"]  # what she saw stays as it is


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
    assert orders(s(**FRESH), {GRANARY, FARM}) == [MARKET] + [HOVEL] * 4 + [HUT] * 10 + [POST]
    assert orders(s(**FRESH), {MARKET, HUT, POST}) == [GRANARY] + [HOVEL] * 4 + [FARM] * 7
    assert growth.next_build(s(population=50, housing=50), COST, {HOVEL}) is None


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
    full = dict(population=50, housing=50, peasants=2)
    assert COST[HOVEL] == 6 and COST[FARM] == 5
    assert growth.next_build(s(wood=5, **full), COST, (), work=FARM) == FARM
    assert growth.next_build(s(wood=6, **full), COST, (), work=FARM) == HOVEL
    assert (
        growth.next_build(s(wood=5, **full), COST, ()) is None
    )  # her reckoning names no workplace
    assert growth.next_build(s(wood=4, **full), COST, (), work=FARM) is None
    # and the hovel goes first however many are free - 24 is what a camp fire holds (team probes 32 to 34)
    crowded = s(wood=6, population=50, housing=50, peasants=24)
    assert growth.wanted(crowded, (), FARM) == HOVEL
