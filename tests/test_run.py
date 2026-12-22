"""SamurAI's player (ai/run.py, class Player): what she sends for a row of views, with a stand-in for the bridge.

The stand-in answers with the bridge's own line formats (probe match of 22.12.2026). No game, no clock: every test hands
her views one by one."""

import importlib.util
from pathlib import Path

PATH = Path(__file__).resolve().parent.parent / "ai" / "run.py"
spec = importlib.util.spec_from_file_location("samurai_run", PATH)
run = importlib.util.module_from_spec(spec)
spec.loader.exec_module(run)

TABLE = {
    "BT_STONEKEEP": {"mapper": 1, "b": 7, "laufzeit": 41},
    "BT_WOODCUTTERSHUT": {"mapper": 51, "b": 3, "laufzeit": 3},
    "BT_GRANARY": {"mapper": 80, "b": 4, "laufzeit": 19},
    "BT_APPLEFARM": {"mapper": 72, "b": 10, "laufzeit": 32},
    "BT_HOVEL": {"mapper": 54, "b": 4, "laufzeit": 1},
}
COSTS = {
    3: 3,
    19: 5,
    32: 5,
    1: 6,
}  # source: the game's cost table, read through the bridge on 23.12.2026 ("kosten")
TREES = (
    "nr art zustand x y stufe rest voll groesse\n1 10 2 300 200 4 0 0 0\n2 10 2 100 100 4 0 0 0\n"
)


class Bridge:
    """Stands in for the bridge: remembers every command and answers in the bridge's line formats."""

    def __init__(self, free=True, keep=True):
        self.sent, self.free, self.keep = [], free, keep

    def __call__(self, commands):
        self.sent += commands
        c = commands[0]
        if "gebaeude" in c:
            if not self.keep:
                return ["[villagestudio]: GEBAEUDE: 0 gefunden."]
            return [
                "[villagestudio]: GEBAEUDE 7: Typ 41, Spieler 2, Ort (340,196), Eingang (343,199)"
            ]
        if "kosten" in c:
            typ = c["kosten"]["typ"]
            return [
                "[villagestudio]: KOSTEN Typ %d: Holz %d->%d, Stein 0->0"
                % (typ, COSTS[typ], COSTS[typ])
            ]
        if "platzsuche" in c:
            p = c["platzsuche"]
            head = "[villagestudio]: PLATZSUCHE Mapper %d Groesse %d um (%d,%d): " % (
                p["mapper"],
                p["groesse"],
                p["x"],
                p["y"],
            )
            if not self.free:
                return [head + "0 frei von 961 geprueft: "]
            return [
                head
                + "2 frei von 9 geprueft: (%d,%d) (%d,%d)"
                % (p["x"] + 1, p["y"], p["x"] + 2, p["y"])
            ]
        return ["[villagestudio]: QUITTUNG 1"]

    def builds(self):
        return [c["baue"] for c in self.sent if "baue" in c]

    def searches(self):
        return [c["platzsuche"] for c in self.sent if "platzsuche" in c]


def view(
    tick,
    ai_type=0,
    wood=50,
    peasants=4,
    workers=None,
    buildings=None,
    population=4,
    housing=10,
    map_name="A",
):
    units = {"2:1": peasants, "1:1": 4}
    units.update(workers or {})
    built = {"2:41": 1, "1:41": 1}
    built.update(buildings or {})
    you = {"slot": 1, "ai_type": 0, "goods": [0, 50] + [0] * 22, "population": 4, "housing": 10}
    her = {
        "slot": 2,
        "ai_type": ai_type,
        "goods": [0, wood] + [0] * 22,
        "population": population,
        "housing": housing,
    }
    return {
        "tick": tick,
        "map": map_name,
        "players": [you, her],
        "units": units,
        "buildings": built,
    }


def player(bridge, **more):
    said = []
    p = run.Player(bridge, TABLE, lambda name: TREES, said.append, **more)
    return p, said


def taken_over(bridge, **more):
    p, said = player(bridge, **more)
    p.step(view(1, ai_type=run.SAMURAI))
    p.step(view(2))
    return p, said


def test_she_takes_only_the_place_that_shows_samurai_and_confirms_it_in_the_next_view():
    bridge = Bridge()
    p, said = player(bridge)
    p.step(view(1, ai_type=run.SAMURAI))
    assert [c["poke"] for c in bridge.sent] == [0x0191DE18, 0x011654E0, 0x0191DE84]
    assert p.slot is None
    p.step(view(2, ai_type=run.SAMURAI))
    assert p.slot is None and not bridge.builds()
    p.step(view(3, ai_type=0))
    assert p.slot == 2


def test_in_a_match_without_her_she_sends_nothing():
    bridge = Bridge()
    p, said = player(bridge)
    for tick in (1, 2, 3):
        p.step(view(tick, ai_type=5))
    assert bridge.sent == []
    assert len([line for line in said if "nicht als Gegner" in line]) == 1


def test_the_first_hut_goes_next_to_the_nearest_tree_and_nothing_follows_until_the_eye_shows_it():
    bridge = Bridge()
    p, said = taken_over(bridge)
    p.step(view(3))
    assert bridge.builds() == [{"mapper": 51, "x": 301, "y": 200, "groesse": 3, "richtung": 0}]
    p.step(view(4))
    p.step(view(5))
    assert len(bridge.builds()) == 1
    p.step(view(6, wood=47, buildings={"2:3": 1}))
    assert [b["mapper"] for b in bridge.builds()] == [51, 80]
    assert bridge.builds()[1]["x"] == 341


def test_a_workplace_without_its_worker_holds_the_next_one_back():
    bridge = Bridge()
    p, said = taken_over(bridge)
    both = {"2:3": 1, "2:19": 1}
    p.step(view(3, buildings=both))
    assert [b["mapper"] for b in bridge.builds()] == [72]
    p.step(view(4, buildings=dict(both, **{"2:32": 1})))
    assert [b["mapper"] for b in bridge.builds()] == [72, 51]
    filled = dict(both, **{"2:32": 1, "2:3": 2})
    p.step(view(5, peasants=2, buildings=filled))
    assert len(bridge.builds()) == 2
    p.step(view(6, peasants=1, workers={"2:3": 2, "2:13": 1}, buildings=filled))
    assert [b["mapper"] for b in bridge.builds()] == [72, 51, 72]


def test_without_wood_she_builds_nothing_and_asks_the_game_for_no_place():
    bridge = Bridge()
    p, said = taken_over(bridge)
    p.step(view(3, wood=2))
    assert bridge.builds() == [] and bridge.searches() == []


def test_no_free_place_is_said_once_and_not_searched_again_every_view():
    bridge = Bridge(free=False)
    p, said = taken_over(bridge)
    p.step(view(3))
    searched = len(bridge.searches())
    assert searched > 0 and bridge.builds() == []
    p.step(view(4))
    p.step(view(5))
    assert len(bridge.searches()) == searched
    assert len([line for line in said if "keinen freien Platz" in line]) == 1


def test_without_a_keep_she_does_not_build():
    bridge = Bridge(keep=False)
    p, said = taken_over(bridge)
    p.step(view(3))
    assert bridge.builds() == []


def test_a_new_match_starts_from_nothing():
    bridge = Bridge()
    p, said = taken_over(bridge)
    p.step(view(3))
    assert p.order is not None
    p.step(view(1, ai_type=5))
    assert p.slot is None and p.order is None and p.home is None
    p.step(view(2, ai_type=5, map_name="B"))
    assert len(bridge.builds()) == 1


def test_an_open_order_stays_open_without_a_limit_and_moves_to_the_next_place_with_one():
    bridge = Bridge()
    p, said = taken_over(bridge)
    p.step(view(3))
    for tick in range(4, 300):
        p.step(view(tick))
    assert len(bridge.builds()) == 1

    bridge = Bridge()
    limit = 5
    p, said = taken_over(bridge, order_ticks=limit)
    p.step(view(3))
    p.step(view(3 + limit))
    assert len(bridge.builds()) == 1
    p.step(view(4 + limit))
    assert [(b["x"], b["y"]) for b in bridge.builds()] == [(301, 200), (302, 200)]


def test_a_given_place_is_played_without_taking_over():
    bridge = Bridge()
    p, said = player(bridge, slot=2)
    p.step(view(200))
    assert not [c for c in bridge.sent if "poke" in c]
    assert [b["mapper"] for b in bridge.builds()] == [51]


def test_a_second_samurai_for_the_same_game_gets_no_lock():
    name = "SamurAI-test-%d" % id(run)
    first = run.only_one(name)
    assert first is not None
    assert run.only_one(name) is None
    assert run.only_one(name + "-other") is not None


def test_the_limit_for_an_open_order_comes_from_the_one_place_for_limits():
    from selfaware import limits

    assert isinstance(limits.BUILD_ORDER_TICKS, int) and limits.BUILD_ORDER_TICKS > 0
    text = PATH.read_text(encoding="utf-8")
    assert 'getattr(limits, "BUILD_ORDER_TICKS", None)' in text
