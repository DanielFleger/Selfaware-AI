# -*- coding: utf-8 -*-
"""ai/brain/garrison.py: how many soldiers a computer lord has by the tick, out of what the matches against him have shown."""

import importlib.util
import json
from itertools import pairwise
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
CATALOG = ROOT / "ai" / "catalog"


def load(name):
    spec = importlib.util.spec_from_file_location(
        "samurai_" + name, ROOT / "ai/brain" / (name + ".py")
    )
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


garrison = load("garrison")
SNAKE, SALADIN = 2, 5  # source: ai/catalog/fight.json, "lords"


@pytest.mark.parametrize("lord", sorted(garrison.TABLES))
@pytest.mark.parametrize("shooters", [True, False])
def test_a_lord_has_so_many_soldiers_as_his_castles_had_at_that_tick(lord, shooters):
    table = garrison.TABLES[lord][shooters]
    assert garrison.at(lord, shooters, 0) == table[0][1]
    for tick, number in table:
        assert garrison.at(lord, shooters, tick) == number
    for (tick, number), (later, more) in pairwise(table):
        assert garrison.at(lord, shooters, (tick + later) / 2) == (number + more) / 2
    assert garrison.at(lord, shooters, 10**6) == table[-1][1]


def test_what_comes_until_then_is_the_difference_and_never_less_than_nobody():
    more = garrison.at(SALADIN, True, 4000) - garrison.at(SALADIN, True, 1000)
    assert garrison.comes(SALADIN, True, 1000, 4000) == more > 0
    assert (
        garrison.comes(SALADIN, True, 4000, 4000) == garrison.comes(SALADIN, True, 4000, 1000) == 0
    )


def test_of_whom_she_knows_nothing_she_expects_the_mean_of_all_she_knows():
    known = [garrison.at(lord, True, 3000) for lord in garrison.TABLES]
    assert garrison.at(None, True, 3000) == garrison.at(999, True, 3000) == sum(known) / len(known)


def test_the_catalog_names_lords_the_game_has_and_castles_that_only_grow():
    lords = json.loads((CATALOG / "garrisons.json").read_text(encoding="utf-8"))["lords"]
    fight = json.loads((CATALOG / "fight.json").read_text(encoding="utf-8"))
    assert lords and set(lords) <= set(fight["lords"])
    for row in lords.values():
        assert row["name"] and row["castles"] > 0 and str(row["most_fight_as"]) in fight["health"]
        for kind in ("fighters", "shooters"):
            ticks, numbers = zip(*row[kind], strict=True)
            assert list(ticks) == sorted(set(ticks)) and list(numbers) == sorted(numbers)
