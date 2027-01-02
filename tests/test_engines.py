"""Her hands for siege engines: what goes to the game for each order, and what she reads of an engine."""

import importlib.util
import pathlib
import sys

import pytest

HERE = pathlib.Path(__file__).resolve().parent


def load(name):
    spec = importlib.util.spec_from_file_location(
        "tested_" + name, HERE.parent / "ai" / "hands" / (name + ".py")
    )
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


hands, engines = load("hands"), load("engines")
CATAPULT, TREBUCHET, RAM = 39, 40, 59  # source: OpenSHC, UnitType.hpp


def bridge(sent, memory=None, refuse=()):
    """Stands in for the game's bridge: answers builds, recruits, game commands and orders, and reads from `memory`."""

    def answers(commands):
        lines = []
        for command in commands:
            if "peek" in command:
                value = (memory or {}).get(command["peek"], 0)
                lines.append("PEEK 0x%08X: %08X" % (command["peek"], value))
                continue
            sent.append(command)
            taken = "abgesetzt=%s" % ("false" if len(sent) - 1 in refuse else "true")
            for word in ("baue", "werbe", "spielbefehl"):
                if word in command:
                    lines.append("%s Tick 9: %s" % (word.upper(), taken))
            if "angriff" in command:
                men = len(command["angriff"]["einheiten"])
                lines.append("ANGRIFF eingereiht Tick 9: %d Einheiten, Schlange 1" % men)
            if "platzkarte" in command:
                lines.append("PLATZKARTE geschrieben")
        return lines

    return answers


def battery(sent, **more):
    return engines.Battery(hands.Hands(bridge(sent, **more), 2))


def test_a_tent_is_an_ordinary_build_three_tiles_wide():
    sent = []
    assert battery(sent).set_tent(TREBUCHET, (120, 87))
    [command] = sent
    assert command["player"] == 2
    assert command["baue"] == {"mapper": 191, "x": 120, "y": 87, "groesse": 3, "richtung": 15}


def test_a_tent_the_game_does_not_take_is_no_tent():
    assert not battery([], refuse=(0,)).set_tent(CATAPULT, (120, 87))


def test_engineers_are_recruited_one_order_each():
    sent = []
    assert battery(sent).recruit(3) == 3
    assert [command["werbe"]["typ"] for command in sent] == [engines.ENGINEER] * 3


@pytest.mark.parametrize(
    ("what", "aim", "order"),
    [
        ("tent", 412, {"zelt": 412}),
        ("man", 77, {"bemannen": 77}),
        ("leave", 77, {"verlassen": 77}),
        ("building", 31, {"gebaeude": 31}),
        ("wall", (120, 87), {"mauerfeld": [120, 87]}),
        ("ground", (120, 87), {"boden": [120, 87]}),
    ],
)
def test_every_order_says_who_and_what_at(what, aim, order):
    sent = []
    [told] = battery(sent).tell([([5, 6], what, aim)])
    assert told.answer == "queued"
    assert sent == [{"player": 2, "angriff": {"einheiten": [5, 6], **order}}]


def test_every_engine_gets_its_own_stones():
    sent = []
    assert battery(sent, refuse=(1,)).bring_stones([77, 78]) == [True, False]
    assert [command["spielbefehl"] for command in sent] == [
        {"nr": 86, "werte": [77, 0]},
        {"nr": 86, "werte": [78, 0]},
    ]
    assert battery([]).bring_stones([]) == []


def test_she_sees_who_is_missing_and_what_is_left_to_shoot():
    def at(nr, field):
        return hands.UNITS + nr * hands.UNIT_SIZE + field

    memory = {
        at(77, engines.CREW): 2,
        at(77, engines.AMMUNITION): 14,
        at(78, engines.CREW): 4,
        at(78, engines.AMMUNITION): 9,
    }
    states = battery([], memory=memory).states({77: TREBUCHET, 78: RAM})
    assert states == {77: engines.State(2, 1, 14), 78: engines.State(4, 0, None)}
    assert battery([]).states({}) == {}


def test_only_the_tiles_the_game_allows_are_places_for_a_tent():
    text = "x0=180 y0=190\n+.+\n.+.\n"
    found = battery([]).free_places({"platzkarte.txt": text}.get, CATAPULT, (181, 191), 1)
    assert found == [(180, 190), (182, 190), (181, 191)]


def test_a_full_crew_builds_fastest_and_more_men_are_no_help():
    alone, crew = engines.updates_to_build(TREBUCHET, 1), engines.updates_to_build(TREBUCHET)
    assert alone == 641 and crew == 214
    assert engines.updates_to_build(TREBUCHET, 9) == crew


def test_an_engine_costs_its_tent_and_its_men():
    assert engines.price(TREBUCHET) == 150 + 3 * 30
    assert engines.price(CATAPULT) == 150 + 2 * 30
