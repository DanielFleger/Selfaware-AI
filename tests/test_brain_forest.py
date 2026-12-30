"""ai/brain/forest.py: what a woodcutter's hut brings at its place."""

import importlib.util
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]


def load(name):
    spec = importlib.util.spec_from_file_location(
        "forest_test_" + name, ROOT / "ai" / "brain" / (name + ".py")
    )
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


forest, layout, economy = load("forest"), load("layout"), load("economy")
YEAR = economy.PAYBACK_MONTHS * economy.MONTH_TICKS
FULL = 9  # source: shc-lexicon worker_states/helper_1_woodcutter_fletcher_poleturner.md - logs in a grown tree


def at(tiles):
    """A tile so many tiles east of her store."""
    return (100 + tiles, 100)


def wood(trees, huts=(), ticks=YEAR):
    return forest.Forest(trees, [at(0)], huts, ticks)


def round_of(to_tree, to_store):
    """The ticks of a whole round, reckoned here on its own: three logs, sawing, and the ways there and back."""
    return 701 + 1396 + 3 * 48 * to_tree + 48 * to_store


@pytest.mark.parametrize("away", [1, 2, 5, 20])
def test_a_hut_brings_a_load_for_every_round_and_a_round_is_as_long_as_its_ways(away):
    never_empty = {at(20 + away): 1000}
    expected = 18 * YEAR / round_of(away - 1, 20)
    assert wood(never_empty).brings(at(20)) == pytest.approx(expected, rel=0.01)


def test_a_tree_of_nine_logs_gives_three_loads_and_then_the_man_walks_to_the_next():
    assert wood({at(21): FULL}, ticks=10 * YEAR).brings(at(20)) == pytest.approx(3 * 18)
    alone, both = wood({at(21): FULL}), wood({at(21): FULL, at(50): FULL})
    assert both.brings(at(20)) > alone.brings(at(20))
    assert both.brings(at(20)) < wood({at(21): 1000}).brings(at(20))


def test_what_the_others_cut_is_gone_for_the_next_hut():
    trees = {at(21): FULL}
    assert wood(trees).brings(at(20)) > 0
    assert wood(trees, huts=[at(20)]).brings(at(20)) == 0
    # two men share a tree: together they bring no more than what is in it
    assert sum(wood(trees, huts=[at(20), at(20)], ticks=10 * YEAR).brought) <= 3 * 18


def test_asking_for_one_more_hut_changes_nothing_for_the_next_question():
    place = wood({at(21): FULL, at(25): FULL}, huts=[at(20)])
    first = place.brings(at(24))
    assert place.brings(at(24)) == first


def test_a_man_without_a_tree_brings_nothing():
    assert wood({}).brings(at(20)) == 0
    assert wood({}, huts=[at(20)]).brought == [0]
    assert wood({}).best([]) == []


def test_the_next_hut_goes_to_another_tree_once_the_first_is_shared():
    trees = {at(20): FULL, at(30): FULL, at(90): FULL}
    first = wood(trees).best(list(trees))[0][1]
    second = wood(trees, huts=[first]).best(list(trees))[0][1]
    assert (first, second) == (at(20), at(30))


def test_the_best_tree_is_the_best_of_all_though_few_are_looked_at():
    # the bound (at_most) may only leave out trees that cannot win: against looking at every tree
    trees = {(100 + 7 * i % 90, 100 + 13 * i % 80): 1 + i % FULL for i in range(200)}
    place = wood(trees, huts=[(110, 110), (130, 120), (112, 140)])
    every = sorted((place.brings(tree) for tree in trees), reverse=True)
    for sure in (1, 5):
        looked_at = [found for found, _tree in place.best(list(trees), sure)]
        assert looked_at[:sure] == pytest.approx(every[:sure]) and len(looked_at) < len(trees)
    assert all(place.at_most(tree) >= place.brings(tree) for tree in trees)


def test_a_hut_opens_below_the_middle_of_its_three_tiles():
    assert layout.hut_doors([(10, 20)]) == [(11, 23)]


def test_of_two_huts_at_the_same_trees_neither_is_missed_much_and_the_only_one_is():
    trees = {at(21): FULL, at(22): FULL}
    alone, shared = wood(trees, huts=[at(20)]), wood(trees, huts=[at(20), at(20)], ticks=10 * YEAR)
    assert alone.loses(0) == pytest.approx(alone.brought[0]) and alone.loses(0) > 0
    # each of them brings a half, and without him the other one fells it all
    assert shared.brought[0] > 0 and shared.loses(0) == pytest.approx(0, abs=1e-6)
    assert trees == {at(21): FULL, at(22): FULL}


MONTH = economy.MONTH_TICKS
NEVER_EMPTY = {at(21): 1000}


def months_of(season, huts, months, trees=NEVER_EMPTY):
    """What should have come in, month by month."""
    return [season.until(month * MONTH, trees, [at(0)], huts) for month in range(1, months + 1)]


def test_wood_is_due_in_the_month_its_load_arrives_and_not_before():
    a_round = round_of(0, 20)
    due = months_of(forest.Season(), {at(20): 0}, 20)
    assert due[: int(a_round // MONTH)] == [0] * int(a_round // MONTH)
    assert set(due) == {0, 18} and sum(due) == 18 * int(20 * MONTH // a_round)


def test_a_hut_is_followed_from_the_tick_it_stood_and_forgotten_when_it_is_gone():
    late, never = {at(20): 5 * MONTH}, forest.Season()
    assert sum(months_of(never, late, 5)) == 0
    a_round = round_of(0, 20)
    assert sum(months_of(forest.Season(), late, 20)) == 18 * int(15 * MONTH // a_round)
    # torn down before its first load was home
    season = forest.Season()
    assert season.until(MONTH, NEVER_EMPTY, [at(0)], {at(20): 0}) == 0
    assert season.until(20 * MONTH, NEVER_EMPTY, [at(0)], {}) == 0


def test_the_trees_of_the_games_list_count_and_not_the_ones_she_thinks_are_left():
    # an enemy fires her wood: from that month on nothing is due
    season = forest.Season()
    season.until(MONTH, {}, [at(0)], {at(20): 0})
    assert sum(season.until(m * MONTH, {}, [at(0)], {at(20): 0}) for m in range(2, 20)) == 0
    # and once there is a tree again the man goes there
    season.until(20 * MONTH, NEVER_EMPTY, [at(0)], {at(20): 0})
    more = [season.until(m * MONTH, NEVER_EMPTY, [at(0)], {at(20): 0}) for m in range(21, 30)]
    assert sum(more) > 0


def test_without_a_store_nothing_is_due():
    assert forest.Season().until(MONTH, NEVER_EMPTY, [], {at(20): 0}) == 0
