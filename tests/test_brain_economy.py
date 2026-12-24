"""SamurAI's economy (ai/brain/economy.py): the next building with the mercenary post, and the tax level."""

import importlib.util
from pathlib import Path

import pytest

PATH = Path(__file__).resolve().parent.parent / "ai" / "brain" / "economy.py"
spec = importlib.util.spec_from_file_location("samurai_economy", PATH)
economy = importlib.util.module_from_spec(spec)
spec.loader.exec_module(economy)

growth, POST = economy.growth, economy.POST
TYPES = {
    growth.HUT: 3,
    growth.GRANARY: 19,
    growth.APPLE_FARM: 32,
    growth.HOVEL: 1,
    POST: 8,
}  # source: VillageStudio/lib/gebaeude.json, "laufzeit"
COST = {
    growth.HUT: 3,
    growth.GRANARY: 5,
    growth.APPLE_FARM: 5,
    growth.HOVEL: 6,
    POST: 10,
}  # source: the game's cost table, read 23.12.2026; the post from altbestand 2
ENOUGH = economy.POST_AFTER_PEOPLE
ME = 3


def build(people=ENOUGH, wood=50, buildings=None, blocked=(), units=None, at_the_fire=None):
    """What she builds next on place 3 with one hut and one granary, nobody idle and room for more people.
    `at_the_fire` is what the list of units shows of her peasants; None: she has no list."""
    have = {3: 1, 19: 1} if buildings is None else buildings
    her = {"slot": ME, "goods": [0, wood] + [0] * 22, "population": people, "housing": people + 8}
    you = {"slot": 1, "goods": [0, 999] + [0] * 22, "population": 99, "housing": 99}
    tables = {
        "units": {"%d:3" % ME: 1} if units is None else units,
        "buildings": {"%d:%d" % (ME, kind): number for kind, number in have.items()} or [],
    }
    s = {"population": people, "wood": wood, "buildings": have, "waiting_peasants": at_the_fire}
    reckoned = economy.counted(s, dict(tables, players=[you, her]), ME, TYPES)
    return economy.next_build(s, reckoned, COST, blocked)


def test_she_builds_the_post_as_soon_as_she_has_the_people_and_the_wood():
    assert build() == POST
    assert build(people=ENOUGH - 1) is None
    assert build(wood=COST[POST]) == POST


def test_while_the_wood_for_the_post_is_missing_she_goes_on_growing():
    idle = {"%d:3" % ME: 1, "%d:1" % ME: 2}
    assert build(wood=COST[POST] - 1, units=idle) == growth.APPLE_FARM


def test_she_never_builds_a_second_post():
    assert build(buildings={3: 1, 19: 1, 8: 1}) is None


def test_a_post_the_map_has_no_place_for_is_passed_over():
    idle = {"%d:3" % ME: 1, "%d:1" % ME: 2}
    assert build(blocked={POST}, units=idle) == growth.APPLE_FARM


def test_before_she_has_the_people_the_growth_phase_decides_as_before():
    assert build(people=4, buildings={}) == growth.HUT
    assert build(people=4, buildings={3: 1}) == growth.GRANARY


def test_empty_tables_that_arrive_as_lists_are_read_as_empty():
    assert build(people=4, buildings={}, units=[]) == growth.HUT


def tax(popularity, change=0.0, people=4, housing=10):
    """Her tax level. By default her houses are not full: people can still come."""
    s = {"popularity": popularity, "weekly_change_without_tax": change}
    return economy.tax_level(dict(s, population=people, housing=housing))


@pytest.mark.parametrize(
    "popularity, change, level",
    [
        (100.0, 0.0, 3),  # nothing to spare: no tax (it reads +0.25 a week)
        (60.0, 0.0, 3),  # how popular she is does not count while people can still come
        (100.0, 0.5, 4),  # level 4 costs 0.5
        (100.0, 0.49, 3),
        (100.0, 2.0, 7),  # double rations pay for level 7
        (100.0, 6.0, 11),
        (100.0, 50.0, 11),  # there is no level above 11
    ],
)
def test_the_tax_is_the_highest_her_other_gains_pay_for(popularity, change, level):
    assert tax(popularity, change) == level


@pytest.mark.parametrize("popularity, change", [(50.0, -1.0), (20.0, -5.0), (100.0, -0.25)])
def test_when_her_popularity_falls_anyway_she_takes_no_tax_but_never_pays_her_people(
    popularity, change
):
    assert tax(popularity, change) == economy.NO_TAX


@pytest.mark.parametrize(
    "popularity, change, people, level",
    [
        (
            100.0,
            0.0,
            10,
            4,
        ),  # houses full, room above fifty: low taxes (ai/catalog/tactics.json eco.tax_low_first)
        (100.0, 0.0, 12, 4),  # more people than room
        (100.0, 0.0, 9, 3),  # people can still come: popularity is what brings them
        (50.5, 0.0, 10, 4),  # a week of low taxes costs half a point: 50 is left
        (50.4, 0.0, 10, 3),  # one week would take her below fifty, and people would leave
        (60.0, -11.0, 10, 3),  # she loses elsewhere already
        (100.0, 2.0, 10, 7),  # what her other gains pay for is more than low taxes: that stays
    ],
)
def test_with_full_houses_and_room_above_fifty_she_takes_low_taxes(
    popularity, change, people, level
):
    assert tax(popularity, change, people=people) == level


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
