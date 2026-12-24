"""SamurAI's player (ai/run.py, class Player): what she sends for a row of views, with a stand-in for the bridge.

The stand-in answers in the bridge's own line formats (logik.lua). No game, no clock: every test hands her views one by
one. Several cases come from the checker's findings of 23.12.2026."""

import datetime
import importlib.util
import json
import os
import sys
from pathlib import Path

import pytest

EYE_TICK, EYE_VIEW = (
    0x0117CADC,
    0x01FE7D1C,
)  # source: ai/eye/eye.lua TICK and VIEW (the same addresses)
PATH = Path(__file__).resolve().parent.parent / "ai" / "run.py"
spec = importlib.util.spec_from_file_location("samurai_run", PATH)
run = importlib.util.module_from_spec(spec)
spec.loader.exec_module(run)
hands = run.hands

TABLE = {
    "BT_WOODCUTTERSHUT": {"mapper": 51, "b": 3, "laufzeit": 3, "name": "Holzfaellerhuette"},
    "BT_GRANARY": {"mapper": 80, "b": 4, "laufzeit": 19, "name": "Kornspeicher"},
    "BT_APPLEFARM": {"mapper": 72, "b": 10, "laufzeit": 32, "name": "Apfelplantage"},
    "BT_HOVEL": {"mapper": 54, "b": 4, "laufzeit": 1, "name": "Huette"},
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
HOME = (
    134,
    135,
)  # source: her keep in probe 2 of 23.12.2026 (probe2_samurai_lauf.txt, "Ihr Bergfried steht bei")
OTHER = (
    344,
    195,
)  # source: where the other castle's lord stood in probe 1 of 22.12.2026 (probe1_ergebnis.txt)
GAME = {  # source: the vanilla instance on the laptop, 24.12.2026 (the size of its program, one of its extensions)
    "instance": "vanilla",
    "folder": "c:/game",
    "exe_bytes": 8383664,
    "extensions": [{"name": "aiSwapper", "version": "1.3.0"}],
}
WHEN = datetime.datetime(2026, 12, 24, 13, 59, 1, tzinfo=datetime.timezone.utc)


class Bridge:
    """Stands in for the bridge: remembers every command and answers in the bridge's line formats.

    free: how many free places lie in a row east of a search's centre (a number, or {mapper: number}). silent: {command word: how many times it gets no
    answer}. keep: the keep type both players have. refuse / unstamped: what happens to builds."""

    def __init__(self, free=40, silent=None, keep=41, refuse=0, unstamped=False):
        self.sent, self.free, self.keep = [], free, keep
        self.silent = dict(silent or {})
        self.refuse, self.unstamped = refuse, unstamped

    def __call__(self, commands):
        self.sent += commands
        c = commands[0]
        word = [
            w
            for w in ("poke", "gebaeude", "kosten", "rohstoffkarte", "platzsuche", "baue")
            if w in c
        ][0]
        if word == "platzsuche" and self.silent.get("wide") and c[word]["r"] > hands.BRIDGE_RADIUS:
            return ["[villagestudio]: QUITTUNG 1"]
        if self.silent.get(word, 0) > 0:
            self.silent[word] -= 1
            return ["[villagestudio]: QUITTUNG 1"]
        if word == "poke":
            return ["[villagestudio]: POKE 0x%08X: 17 -> %d" % (c["poke"], c["wert"])]
        if word == "gebaeude":
            keeps = {2: HOME, 1: OTHER} if c[word]["typ"] == self.keep else {}
            keeps = {s: xy for s, xy in keeps.items() if c[word].get("spieler") in (None, s)}
            lines = [
                "[villagestudio]: GEBAEUDE %d: Typ %d, Spieler %d, Ort (%d,%d), Eingang (0,0)"
                % ((s + 5, self.keep, s) + xy)
                for s, xy in keeps.items()
            ]
            return lines + ["[villagestudio]: GEBAEUDE: %d gefunden." % len(keeps)]
        if word == "kosten":
            typ = c[word]["typ"]
            return [
                "[villagestudio]: KOSTEN Typ %d: Holz %d->%d, Stein 0->0"
                % (typ, COSTS[typ], COSTS[typ])
            ]
        if word == "rohstoffkarte":
            return [
                "[villagestudio]: ROHSTOFFKARTE (0,0)-(0,0): .=1; Baeume 2 von maxTreeCount 3 -> abzug/rohstoffe.txt, baeume.txt"
            ]
        if word == "platzsuche":
            p = c[word]
            n = self.free.get(p["mapper"], 40) if isinstance(self.free, dict) else self.free
            free = [(p["x"] + i, p["y"]) for i in range(1, n + 1) if i <= p["r"]][: p["max"]]
            head = "[villagestudio]: PLATZSUCHE Mapper %d Groesse %d um (%d,%d): " % (
                p["mapper"],
                p["groesse"],
                p["x"],
                p["y"],
            )
            return [
                head
                + "%d frei von 9 geprueft: " % len(free)
                + " ".join("(%d,%d)" % f for f in free)
            ]
        lines = []
        if self.unstamped:
            lines.append(
                "[villagestudio]: ABSENDER: Eintrag 5 passt nicht (Art 28, Zustand 0) - Befehl 28 nicht gestempelt"
            )
        taken = "true"
        if self.refuse > 0:
            self.refuse -= 1
            taken = "false"
        b = c[word]
        return lines + [
            "[villagestudio]: BAUE Tick 9: Mapper %d bei (%d,%d), Groesse %d, Drehung 0 - abgesetzt=%s"
            % (b["mapper"], b["x"], b["y"], b["groesse"], taken)
        ]

    def builds(self):
        return [c["baue"] for c in self.sent if "baue" in c]

    def searches(self):
        return [c["platzsuche"] for c in self.sent if "platzsuche" in c]

    def pokes(self):
        return [c["poke"] for c in self.sent if "poke" in c]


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
    keep=41,
    her_keeps=1,
    screen=14,
):
    units = {"2:1": peasants, "1:1": 4}
    units.update(workers or {})
    built = {"2:%d" % keep: her_keeps, "1:%d" % keep: 1}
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
        "view": screen,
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


def test_she_takes_only_the_place_that_shows_samurai_and_repeats_until_the_eye_confirms_it():
    bridge = Bridge()
    p, said = player(bridge)
    p.step(view(1, ai_type=run.SAMURAI))
    assert bridge.pokes() == [0x0191DE18, 0x011654E0, 0x0191DE84]
    assert p.slot is None
    p.step(view(2, ai_type=run.SAMURAI))
    assert bridge.pokes() == [0x0191DE18, 0x011654E0, 0x0191DE84] * 2
    assert p.slot is None and not bridge.builds()
    p.step(view(3, ai_type=0))
    assert p.slot == 2
    assert len([line for line in said if "übernimmt" in line]) == 1


def test_a_take_over_that_got_no_answer_is_tried_again_at_the_next_view():
    bridge = Bridge(silent={"poke": 1})
    p, said = player(bridge)
    with pytest.raises(hands.NoAnswer):
        p.step(view(1, ai_type=run.SAMURAI))
    assert p.slot is None
    p.step(view(2, ai_type=run.SAMURAI))
    assert bridge.pokes()[-3:] == [0x0191DE18, 0x011654E0, 0x0191DE84]
    p.step(view(3, ai_type=0))
    assert p.slot == 2


def test_in_a_match_without_her_she_sends_nothing():
    bridge = Bridge()
    p, said = player(bridge)
    for tick in (1, 2, 3):
        p.step(view(tick, ai_type=5))
    assert bridge.sent == []
    assert len([line for line in said if "nicht als Gegner" in line]) == 1


def test_with_two_samurais_she_plays_the_first_place_and_says_so_once():
    bridge = Bridge()
    p, said = player(bridge)
    both = view(1, ai_type=run.SAMURAI)
    both["players"][0]["ai_type"] = run.SAMURAI
    p.step(both)
    p.step(both)
    assert set(bridge.pokes()) == {0x0191DE10 + 4, 0x0115BDF8 + 0x39F4 + 0x2300, 0x0191DE7C + 4}
    assert len([line for line in said if "2 SamurAIs" in line]) == 1


def test_the_first_hut_goes_next_to_the_nearest_tree_and_nothing_follows_until_the_eye_shows_it():
    bridge = Bridge()
    p, said = taken_over(bridge)
    p.step(view(3))
    assert bridge.builds() == [{"mapper": 51, "x": 101, "y": 100, "groesse": 3, "richtung": 0}]
    p.step(view(4))
    p.step(view(5))
    assert len(bridge.builds()) == 1
    p.step(view(6, wood=47, buildings={"2:3": 1}))
    assert [b["mapper"] for b in bridge.builds()] == [51, 80]
    assert (bridge.builds()[1]["x"], bridge.builds()[1]["y"]) == (HOME[0] + 1, HOME[1])
    assert any("Kornspeicher" in line for line in said)


def test_a_workplace_without_its_worker_takes_one_free_peasant():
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


def test_she_looks_no_farther_than_the_nearest_other_castle_is_away():
    bridge = Bridge(free=0)
    p, said = taken_over(bridge)
    p.step(view(3))
    far = hands.distance(HOME, OTHER)
    assert p.reach == far
    radii = [s["r"] for s in bridge.searches() if s["mapper"] == 51]
    assert radii[0] == hands.BRIDGE_RADIUS and radii[-1] == far and max(radii) == far
    assert bridge.builds() == []


def test_a_building_without_a_place_is_passed_over_and_she_goes_on_with_the_next():
    # probe 3 on 23.12.2026: no place left for an apple farm - she stood still with wood, free peasants and full houses
    bridge = Bridge(free={72: 0})
    p, said = taken_over(bridge)
    both = {"2:3": 1, "2:19": 1}
    p.step(view(3, buildings=both))
    assert bridge.builds() == [] and "BT_APPLEFARM" in p.no_place
    p.step(view(4, buildings=both))
    assert [b["mapper"] for b in bridge.builds()] == [51]
    p.step(view(5, peasants=0, population=10, buildings={"2:3": 2, "2:19": 1}))
    assert [b["mapper"] for b in bridge.builds()] == [51, 54]
    assert len([line for line in said if "keinen freien Platz" in line]) == 1


def test_no_free_place_is_said_once_per_building_and_not_searched_again_every_view():
    bridge = Bridge(free=0)
    p, said = taken_over(bridge)
    p.step(view(3))
    p.step(view(4))
    assert p.no_place == {"BT_WOODCUTTERSHUT", "BT_GRANARY"}
    p.step(view(5, population=10))
    p.step(view(6, population=10))
    assert p.no_place == set(run.PLAN)
    searched = len(bridge.searches())
    for tick in (7, 8, 9):
        p.step(view(tick, population=10))
    assert len(bridge.searches()) == searched and bridge.builds() == []
    assert len([line for line in said if "keinen freien Platz" in line]) == len(run.PLAN)


def test_a_near_search_without_an_answer_is_asked_again_and_not_taken_as_no_place():
    bridge = Bridge(silent={"platzsuche": 1})
    p, said = taken_over(bridge)
    with pytest.raises(hands.NoAnswer):
        p.step(view(3))
    assert p.no_place == set() and bridge.builds() == []
    p.step(view(4))
    assert [b["mapper"] for b in bridge.builds()] == [51]


def test_a_wide_search_without_an_answer_leaves_that_building_out_and_is_not_repeated():
    bridge = Bridge(free=0, silent={"wide": True})
    p, said = taken_over(bridge)
    p.step(view(3))
    huts = [s for s in bridge.searches() if s["mapper"] == 51]
    assert (
        len(huts) == 2
        and huts[0]["r"] == hands.BRIDGE_RADIUS
        and p.no_place == {"BT_WOODCUTTERSHUT"}
    )
    for tick in (4, 5, 6, 7):
        p.step(view(tick, population=10))
    assert len([s for s in bridge.searches() if s["mapper"] == 51]) == 2
    assert p.no_place == set(run.PLAN)
    assert len([line for line in said if "ohne Antwort" in line]) == len(run.PLAN)


def test_without_a_keep_she_does_not_build_and_a_lost_keep_stops_her():
    bridge = Bridge()
    p, said = taken_over(bridge)
    p.step(view(3, her_keeps=0))
    assert bridge.builds() == [] and p.home is None

    bridge = Bridge()
    p, said = taken_over(bridge)
    p.step(view(3))
    p.step(view(4, wood=47, buildings={"2:3": 1}))
    built = len(bridge.builds())
    for tick in (5, 6, 7):
        p.step(view(tick, wood=40, buildings={"2:3": 1, "2:19": 1}, her_keeps=0))
    assert len(bridge.builds()) == built
    assert len([line for line in said if "Bergfried steht nicht mehr" in line]) == 1


def test_the_other_keep_types_are_found_too():
    for keep in run.KEEPS:
        bridge = Bridge(keep=keep)
        p, said = player(bridge)
        p.step(view(1, ai_type=run.SAMURAI, keep=keep))
        p.step(view(2, keep=keep))
        p.step(view(3, keep=keep))
        assert p.home == HOME and len(bridge.builds()) == 1


def test_a_build_without_her_stamp_stops_her_for_the_match():
    bridge = Bridge(unstamped=True)
    p, said = taken_over(bridge)
    p.step(view(3))
    assert p.stopped and len(bridge.builds()) == 1
    sent = len(bridge.sent)
    for tick in (4, 5, 60):
        p.step(view(tick))
    assert len(bridge.sent) == sent
    assert len([line for line in said if "HALT" in line]) == 1
    p.step(view(1, ai_type=run.SAMURAI))
    assert not p.stopped


def test_a_build_the_game_refuses_goes_to_the_next_place():
    bridge = Bridge(refuse=1)
    p, said = taken_over(bridge)
    p.step(view(3))
    assert p.order is None
    p.step(view(4))
    assert [(b["x"], b["y"]) for b in bridge.builds()] == [(101, 100), (102, 100)]


def test_a_build_without_an_answer_stays_noted_so_that_no_second_order_goes_out():
    limit = 5
    bridge = Bridge(silent={"baue": 1})
    p, said = taken_over(bridge, order_ticks=limit)
    with pytest.raises(hands.NoAnswer):
        p.step(view(3))
    assert p.order is not None
    p.step(view(4))
    p.step(view(3 + limit))
    assert len(bridge.builds()) == 1
    p.step(view(4 + limit))
    assert [(b["x"], b["y"]) for b in bridge.builds()] == [(101, 100), (102, 100)]


def test_an_open_order_stays_open_without_a_limit():
    bridge = Bridge()
    p, said = taken_over(bridge)
    p.step(view(3))
    for tick in range(4, 300):
        p.step(view(tick))
    assert len(bridge.builds()) == 1


def test_with_the_limit_many_failed_places_do_not_lock_the_building_out():
    # checker, 23.12.2026: the bridge hands back only as many places as asked for; with the nearest ones failed she must
    # still reach the ones behind them
    limit = 2
    bridge = Bridge()
    p, said = taken_over(bridge, order_ticks=limit)
    tick = 3
    for _ in range(12):
        p.step(view(tick))
        tick += limit + 1
    assert [b["x"] for b in bridge.builds()] == list(range(101, 113))
    assert p.no_place == set()


def test_a_new_match_starts_from_nothing():
    bridge = Bridge()
    p, said = taken_over(bridge)
    p.step(view(3))
    assert p.order is not None
    p.step(view(1, ai_type=5))
    assert p.slot is None and p.order is None and p.home is None
    p.step(view(2, ai_type=5, map_name="B"))
    assert len(bridge.builds()) == 1


def test_a_given_place_is_played_without_taking_over():
    bridge = Bridge()
    p, said = player(bridge, slot=2)
    p.step(view(200))
    assert not bridge.pokes()
    assert [b["mapper"] for b in bridge.builds()] == [51]


@pytest.mark.skipif(sys.platform != "win32", reason="the lock is a named mutex of Windows")
def test_a_second_samurai_for_the_same_game_gets_no_lock():
    name = "SamurAI-test-%d" % id(run)
    first = run.only_one(name)
    assert first is not None
    assert run.only_one(name) is None
    assert run.only_one(name + "-other") is not None


def test_she_starts_the_game_and_empties_the_command_file_through_the_one_tool():
    # no second way to start the game: the starter uses shc.py (Daniel 23.12.2026, no own builds beside the commands)
    text = PATH.read_text(encoding="utf-8")
    assert "shc.start_process()" in text and "shc.empty_command_file()" in text
    assert "os.startfile" not in text and "befehl.json" not in text


def test_the_limit_for_an_open_order_comes_from_the_one_place_for_limits():
    from selfaware import limits

    assert isinstance(limits.BUILD_ORDER_TICKS, int) and limits.BUILD_ORDER_TICKS > 0
    text = PATH.read_text(encoding="utf-8")
    assert 'getattr(limits, "BUILD_ORDER_TICKS", None)' in text


def test_a_view_from_the_lobby_is_no_match():
    # probe 3 on 23.12.2026: with SamurAI chosen in the lobby the eye wrote a view (tick 419798) and she sent the take-over
    bridge = Bridge()
    p, said = player(bridge)
    p.step(view(419798, ai_type=run.SAMURAI, screen=20))
    assert bridge.sent == [] and said == []
    p.step(view(1, ai_type=run.SAMURAI))
    assert bridge.pokes() == [0x0191DE18, 0x011654E0, 0x0191DE84]
    p.step(view(2))
    p.step(view(3))
    built = len(bridge.builds())
    assert built == 1
    for tick in (4, 9000):
        p.step(view(tick, ai_type=run.SAMURAI, screen=30))
    assert len(bridge.builds()) == built and p.slot == 2


def test_an_eye_that_does_not_name_the_screen_is_not_played_with():
    bridge = Bridge()
    p, said = player(bridge)
    old = view(1, ai_type=run.SAMURAI)
    del old["view"]
    p.step(old)
    p.step(old)
    assert bridge.sent == []
    assert len([line for line in said if "eye.lua" in line]) == 1


def test_the_eye_next_to_the_bridge_is_replaced_only_when_it_differs(tmp_path):
    assert run.refresh_eye(str(tmp_path)) is True
    source = PATH.parent / "eye" / "eye.lua"
    assert (tmp_path / "eye.lua").read_bytes() == source.read_bytes()
    assert run.refresh_eye(str(tmp_path)) is False
    (tmp_path / "eye.lua").write_bytes(b"-- an older eye")
    assert run.refresh_eye(str(tmp_path)) is True
    assert b"view = int(VIEW)" in (tmp_path / "eye.lua").read_bytes()


def starter_run(monkeypatch, tmp_path, views, argv=(), game=((4711, "game handle"),), fails=()):
    """The starter's own loop (run.main) against stand-ins for Windows, the start check, the tool and the player.
    `views` is what each read of the eye's file gives, as (view, written): the first one before the loop, then one per
    wake-up. `written` stands for the file's time stamp - the same number means the same write of the eye. None stands
    for a read that fell into the eye's swap of the file. After the last read the game ends. `argv` is what she is
    started with. `game` is what the start check answers each time it is asked for the game's process; its last answer
    is repeated. `fails` are the ticks whose view the player cannot take. Returns what happened."""
    from selfaware.game.ucp import shc

    happened = {"said": [], "stepped": [], "channel": [], "at_exit": [], "emptied": 0, "started": 0}
    reads = iter(views)
    processes = list(game)
    (tmp_path / "ucp" / "villagestudio").mkdir(parents=True)  # the bridge's folder in the game
    folder_changed, game_ended = 0, 1  # the place of each handle in the list the loop sleeps on
    woken = []

    class Kernel:
        @staticmethod
        def FindFirstChangeNotificationW(folder, subtree, what):
            return "change handle"

        @staticmethod
        def FindNextChangeNotification(handle):
            return True

    class User:
        @staticmethod
        def MsgWaitForMultipleObjects(count, handles, wait_all, how_long, wake_mask):
            woken.append(count)
            return folder_changed if len(woken) < len(views) else game_ended

    class Handles(list):
        """Stands in for a ctypes handle array: (H * n)(*handles)."""

        def __mul__(self, count):
            return lambda *handles: list(handles)

    class Check:
        k32, u32, H = Kernel, User, Handles()
        FILE_NOTIFY = INFINITE = None
        BAD_HANDLE = object()

        @staticmethod
        def folder():
            return str(tmp_path)

        @staticmethod
        def game_process(base):
            return processes.pop(0) if len(processes) > 1 else processes[0]

    class Channel:
        @staticmethod
        def freigeben():
            happened["channel"].append("given back")

    class Watcher:
        """Stands in for the player: remembers the place she was given and which views reached her."""

        def __init__(self, *args, **more):
            happened["slot"] = args[-1]
            happened["journal"] = more.get("journal")

        def closing(self):
            happened["said_before_closing"] = len(happened["said"])

        def step(self, view):
            if view["tick"] in fails:
                raise RuntimeError("this view cannot be taken")
            happened["stepped"].append((view["tick"], view.get("map"), view.get("view")))

    def load(name, *parts):
        if name == "start_check":
            return Check
        raise OSError("no lexicon in this test")  # she says so and goes on with the code names

    def share_channel():
        happened["channel"].append("taken as a partner before wake-up %d" % (len(woken) + 1))
        return Channel

    def count(what):
        def call():
            happened[what] += 1

        return call

    monkeypatch.setattr(run, "load", load)
    monkeypatch.setattr(run, "say", happened["said"].append)
    monkeypatch.setattr(run, "only_one", lambda name: "lock handle")
    monkeypatch.setattr(run, "building_table", lambda: TABLE)
    monkeypatch.setattr(run, "read_eye", lambda path: next(reads) or (None, None))
    monkeypatch.setattr(run, "Player", Watcher)
    monkeypatch.setattr(run, "MATCHES", str(tmp_path / "matches"))  # no record goes into the repo
    monkeypatch.setattr(run, "game_description", lambda base: dict(GAME, folder=base))
    monkeypatch.setattr(run, "commit", lambda: "abc1234")
    monkeypatch.setattr(run.atexit, "register", happened["at_exit"].append)
    monkeypatch.setattr(shc, "starter_lock_name", lambda: "SamurAI-test")
    monkeypatch.setattr(shc, "share_channel", share_channel)
    monkeypatch.setattr(shc, "start_process", count("started"))
    monkeypatch.setattr(shc, "empty_command_file", count("emptied"))
    happened["code"] = run.main(list(argv))
    return happened


def test_the_starter_takes_the_channel_as_a_partner_and_gives_it_back_at_its_end(
    monkeypatch, tmp_path
):
    # the checker's R1 of 23.12.2026: she sent without being a partner, so a look with shc beside her locked her out
    # ("KANAL BELEGT"), and an order that never went out stayed noted as given
    happened = starter_run(monkeypatch, tmp_path, [(view(1, screen=41), 1)])
    assert happened["channel"] == ["taken as a partner before wake-up 1"]
    for at_her_end in happened["at_exit"]:
        at_her_end()
    assert happened["channel"][1:] == ["given back"]


def test_a_view_is_new_when_the_eye_wrote_its_file_again_also_at_the_same_tick_map_and_screen(
    monkeypatch, tmp_path
):
    # measured in the game on the laptop on 23.12.2026 (pruefe_probelauf_laptop.txt, steps 8 and 9): she had attached to
    # a match held at tick 318, the save was loaded at that very tick, the eye wrote tick 318 on the match screen again -
    # and she took it for the view she had found at her start. It is also the case behind the checker's R5 on the PC.
    views = [
        (view(318), 1),  # what lay in the file when she started: not new
        (
            view(318),
            1,
        ),  # Windows reported a change in the game's folder, but the eye's file is still that write
        (view(318), 2),  # the eye wrote the same tick, map and screen again: the loaded game
        None,  # a read that fell into the eye's swap of the file
        (view(318), 2),
        (view(319), 3),
    ]
    happened = starter_run(monkeypatch, tmp_path, views)
    assert happened["stepped"] == [(318, "A", 14), (319, "A", 14)]


def test_tick_map_and_screen_tell_views_apart_where_the_files_time_cannot(monkeypatch, tmp_path):
    # the checker's R5 of 23.12.2026: the same tick written again with the match screen was skipped. Every read here has
    # the same time stamp, as on a file system that keeps time too coarsely.
    views = [
        (view(50, screen=41), 1),  # what the file held when she started: nothing new
        (view(50, screen=41), 1),
        (view(50, screen=14), 1),  # the same tick, now the match screen
        (view(50, screen=14), 1),
        (
            view(50, screen=14, map_name="B"),
            1,
        ),  # the next match, held at the same tick on another map
        (view(51, screen=14, map_name="B"), 1),
    ]
    happened = starter_run(monkeypatch, tmp_path, views)
    assert happened["stepped"] == [(50, "A", 14), (50, "B", 14), (51, "B", 14)]


def test_when_the_game_ends_she_empties_the_command_file_and_stops(monkeypatch, tmp_path):
    happened = starter_run(monkeypatch, tmp_path, [(view(1, screen=41), 1)])
    assert (happened["code"], happened["emptied"], happened["started"]) == (0, 1, 0)
    assert happened["said"][-1] == "Das Spiel ist beendet. SamurAI hört auf."


NO_GAME_YET = ((None, None), (4711, "game handle"))  # the game is found only at the second look


def test_without_a_running_game_she_starts_it_through_the_one_tool(monkeypatch, tmp_path):
    happened = starter_run(monkeypatch, tmp_path, [(view(1, screen=41), 1)], game=NO_GAME_YET)
    assert (
        happened["started"] == 1
        and "Das Spiel läuft noch nicht. Ich starte es." in happened["said"]
    )
    assert "Das Spiel läuft (Prozess 4711)." in happened["said"]


def test_started_to_attach_she_never_starts_the_game(monkeypatch, tmp_path):
    happened = starter_run(
        monkeypatch, tmp_path, [(view(1, screen=41), 1)], argv=["--attach"], game=NO_GAME_YET
    )
    assert happened["started"] == 0
    assert (
        "Das Spiel läuft (Prozess 4711)." in happened["said"]
    )  # she waits until someone else starts it


def test_with_a_given_place_she_takes_the_view_that_lies_there_at_her_start(monkeypatch, tmp_path):
    # --slot is for a match she already holds: the view in the file is the match itself, not an old one
    views = [(view(200), 1), (view(200), 1), (view(201), 2)]
    happened = starter_run(monkeypatch, tmp_path, views, argv=["--slot", "2"])
    assert happened["slot"] == 2
    assert happened["stepped"] == [(200, "A", 14), (201, "A", 14)]


def test_a_view_she_cannot_take_does_not_end_her_and_is_said_once(monkeypatch, tmp_path):
    views = [(view(1, screen=41), 1), (view(5), 2), (view(6), 3), (view(7), 4)]
    happened = starter_run(monkeypatch, tmp_path, views, fails={5, 6})
    assert happened["stepped"] == [(7, "A", 14)] and happened["code"] == 0
    trouble = [line for line in happened["said"] if "Das ging nicht" in line]
    assert len(trouble) == 1 and trouble[0].startswith("Takt 5:")


def real_eye(tmp_path, monkeypatch, memory):
    """The real ai/eye/eye.lua with `memory` standing in for the game's memory; it writes below tmp_path.
    Returns (its tick function, the folder it writes into)."""
    lupa = pytest.importorskip("lupa")
    folder = tmp_path / "ucp" / "villagestudio"
    folder.mkdir(parents=True)
    monkeypatch.chdir(tmp_path)
    lua = lupa.LuaRuntime(unpack_returned_tuples=True)
    core = lua.eval("{}")
    core.readInteger = core.readSmallInteger = core.readByte = lambda address: memory.get(
        address, 0
    )
    core.readString = lambda address: ""
    lua.globals().core = core
    eye = lua.execute((PATH.parent / "eye" / "eye.lua").read_text(encoding="utf-8"))
    return eye.tick, folder


def test_the_eye_can_swap_its_file_while_she_is_in_the_middle_of_reading_it(tmp_path, monkeypatch):
    # the checker's finding of 24.12.2026: the test further down holds the file with open_shared itself, so read_eye
    # could go back to Python's own open() and no test would notice. Here read_eye holds the file: the eye swaps at the
    # moment the text is read and not yet taken apart.
    memory = {EYE_TICK: 318, EYE_VIEW: 14}
    tick, folder = real_eye(tmp_path, monkeypatch, memory)
    tick()
    take_apart, swapped = json.loads, []

    def loads(text):
        if not swapped:
            swapped.append(True)
            memory[EYE_VIEW] = 41  # the game changes its screen, and the eye swaps the new view in
            tick()
        return take_apart(text)

    monkeypatch.setattr(run.json, "loads", loads)
    seen, _ = run.read_eye(str(folder / "eye.json"))
    assert swapped and seen["view"] == 14  # what she read is the view from before the swap
    assert not (folder / "eye.json.tmp").exists()  # the swap worked: no side file was left
    assert run.read_eye(str(folder / "eye.json"))[0]["view"] == 41


def test_reading_the_eyes_file_leaves_no_handle_open(tmp_path, monkeypatch):
    file = tmp_path / "eye.json"
    file.write_text(json.dumps(view(7)), encoding="utf-8")
    opened, really_open = [], run.open_shared

    def open_shared(path):
        opened.append(really_open(path))
        return opened[-1]

    monkeypatch.setattr(run, "open_shared", open_shared)
    run.read_eye(str(file))
    file.write_text('{"tick": 7, "vi', encoding="utf-8")  # also when the file is not whole
    run.read_eye(str(file))
    assert [handle.closed for handle in opened] == [True, True]


def test_the_eyes_file_is_read_together_with_the_moment_it_was_written(tmp_path):
    file = tmp_path / "eye.json"
    assert run.read_eye(str(file)) == (None, None)  # no file yet
    file.write_text(json.dumps(view(7)), encoding="utf-8")
    assert run.read_eye(str(file)) == (view(7), os.stat(file).st_mtime_ns)
    file.write_text('{"tick": 7, "vi', encoding="utf-8")  # a file that is not whole
    assert run.read_eye(str(file)) == (None, None)


def test_reading_the_eyes_file_does_not_make_the_eyes_swap_fail(tmp_path, monkeypatch):
    # measured on the laptop on 23.12.2026: with the starter attached, the eye's swap failed when the screen changed
    # (19:29:36, the side file stayed and the view was lost); outside the game the real eye.lua showed why - a reader
    # that holds eye.json the way Python's own open() does blocks the eye's remove and rename
    # (DD-Berichte/SAI/belege/2026-12-23_shc-befehle/auge_tausch_mit_leser.txt). The real eye runs here; only the
    # game's memory is a stand-in.
    memory = {EYE_TICK: 318, EYE_VIEW: 14}
    tick, folder = real_eye(tmp_path, monkeypatch, memory)
    tick()
    with run.open_shared(str(folder / "eye.json")) as she_reads:
        memory[EYE_VIEW] = (
            41  # just then the game changes its screen, and the eye swaps the new view in
        )
        tick()
        assert json.loads((folder / "eye.json").read_text(encoding="utf-8"))["view"] == 41
        assert not (folder / "eye.json.tmp").exists()
        assert (
            json.loads(she_reads.read())["view"] == 14
        )  # her handle still holds the view from before the swap


class Notes:
    """Stands in for the journal: keeps what she writes down, in order."""

    def __init__(self):
        self.lines = []

    def enter(self, view, places):
        header = {"map": view.get("map"), "tick": view["tick"], "places": places}
        self.lines.append(("header", header))

    def note(self, kind, **fields):
        self.lines.append((kind, fields))

    def of(self, kind):
        return [fields for of_kind, fields in self.lines if of_kind == kind]

    def events(self):
        return [fields["name"] for fields in self.of("event")]


def test_entering_a_match_is_written_down_with_the_places_that_hold_a_keep():
    notes = Notes()
    p, said = player(Bridge(), journal=notes)
    p.step(view(1, ai_type=run.SAMURAI, screen=41))  # a menu is no match: nothing to write down
    assert notes.lines == []
    p.step(view(1, ai_type=run.SAMURAI))
    you = {"place": 1, "ai_type": 0, "population": 4, "housing": 10}
    her = {"place": 2, "ai_type": run.SAMURAI, "population": 4, "housing": 10}
    assert notes.lines[0] == ("header", {"map": "A", "tick": 1, "places": [you, her]})


def test_a_place_without_a_keep_is_not_named_in_the_header():
    notes = Notes()
    p, said = player(Bridge(), journal=notes)
    p.step(view(1, her_keeps=0))
    assert [place["place"] for place in notes.of("header")[0]["places"]] == [1]


def test_taking_her_place_is_written_down_when_she_sends_it_and_when_the_eye_confirms_it():
    notes = Notes()
    p, said = player(Bridge(), journal=notes)
    for tick, ai_type in ((1, run.SAMURAI), (2, run.SAMURAI), (3, 0)):
        p.step(view(tick, ai_type=ai_type))
    assert notes.of("event") == [
        {"tick": 1, "name": "place_taking", "place": 2},
        {"tick": 3, "name": "place_taken", "place": 2},
    ]


def test_a_match_without_her_is_written_down_as_not_chosen_once():
    notes = Notes()
    p, said = player(Bridge(), journal=notes)
    for tick in (1, 2, 3):
        p.step(view(tick, ai_type=5))
    assert notes.of("event") == [{"tick": 1, "name": "not_chosen"}]


def test_a_place_she_was_started_with_is_written_down_as_given():
    notes = Notes()
    p, said = player(Bridge(), slot=2, journal=notes)
    p.step(view(7))
    assert notes.of("event")[0] == {"tick": 7, "name": "place_given", "place": 2}


def test_what_she_finds_at_her_place_is_written_down_once():
    notes = Notes()
    p, said = taken_over(Bridge(), journal=notes)
    p.step(view(3))
    p.step(view(4))
    found = [e for e in notes.of("event") if e["name"] not in ("place_taking", "place_taken")]
    costs = {"BT_WOODCUTTERSHUT": 3, "BT_GRANARY": 5, "BT_APPLEFARM": 5, "BT_HOVEL": 6}
    assert found == [
        {
            "tick": 3,
            "name": "keep_found",
            "place": 2,
            "home": list(HOME),
            "reach": hands.distance(HOME, OTHER),
        },
        {"tick": 3, "name": "trees_read", "trees": 2},
        {"tick": 3, "name": "costs_read", "costs": costs},
    ]


def test_a_build_order_is_written_down_with_her_numbers_and_then_what_came_of_it():
    notes = Notes()
    p, said = taken_over(Bridge(), journal=notes)
    p.step(view(3))
    assert notes.of("decision") == [
        {
            "tick": 3,
            "wanted": "BT_WOODCUTTERSHUT",
            "because": run.growth.state(view(3), 2, p.types),
            "around": [100, 100],
            "place": [101, 100],
            "answer": "queued",
        }
    ]
    assert notes.of("outcome") == []
    p.step(view(9, buildings={"2:3": 1}))
    assert notes.of("outcome") == [
        {
            "tick": 9,
            "order_tick": 3,
            "wanted": "BT_WOODCUTTERSHUT",
            "place": [101, 100],
            "result": "confirmed",
        }
    ]


def test_an_order_the_eye_never_shows_is_written_down_as_not_built():
    notes = Notes()
    p, said = taken_over(Bridge(), journal=notes, order_ticks=30)
    p.step(view(3))
    p.step(view(40))
    assert [(o["order_tick"], o["result"]) for o in notes.of("outcome")] == [(3, "not_built")]


@pytest.mark.parametrize(
    "bridge, answer, place",
    [
        (lambda: Bridge(refuse=1), "refused", [101, 100]),
        (lambda: Bridge(free=0), "no_place", None),
        (lambda: Bridge(free=0, silent={"wide": True}), "no_answer", None),
        (lambda: Bridge(unstamped=True), "not_stamped", [101, 100]),
    ],
)
def test_what_the_game_answered_to_a_build_is_written_down(bridge, answer, place):
    notes = Notes()
    p, said = taken_over(bridge(), journal=notes)
    p.step(view(3))
    first = notes.of("decision")[0]
    assert (first["wanted"], first["answer"], first["place"]) == (
        "BT_WOODCUTTERSHUT",
        answer,
        place,
    )


def test_that_she_stopped_after_a_build_without_her_stamp_is_written_down():
    notes = Notes()
    p, said = taken_over(Bridge(unstamped=True), journal=notes)
    p.step(view(3))
    assert notes.of("event")[-1] == {"tick": 3, "name": "stopped", "place": 2}


def test_a_place_without_a_keep_and_a_keep_that_is_lost_are_each_written_down_once():
    notes = Notes()
    p, said = taken_over(Bridge(), journal=notes)
    p.step(view(3, her_keeps=0))
    p.step(view(4, her_keeps=0))
    assert notes.events().count("no_keep") == 1
    p.step(view(5))
    p.step(view(6, her_keeps=0))
    p.step(view(7, her_keeps=0))
    assert notes.events().count("keep_lost") == 1


def test_the_end_of_the_game_is_the_last_line_of_the_match_she_was_in():
    notes = Notes()
    p, said = player(Bridge(), journal=notes)
    p.closing()  # no match yet: nothing to close
    assert notes.lines == []
    p.step(view(1, ai_type=run.SAMURAI))
    p.step(view(8))
    p.closing()
    assert notes.lines[-1] == ("event", {"tick": 8, "name": "game_closed"})


def test_a_match_she_plays_gives_a_record_that_reads_back(tmp_path):
    # the real journal and the real file: every line she writes has to pass the record's own list of names
    said = []
    journal = run.record.Journal(
        str(tmp_path), GAME, lambda: WHEN, lambda: "0123abcd4567", said.append, "abc1234"
    )
    p = run.Player(Bridge(), TABLE, lambda name: TREES, said.append, journal=journal)
    for tick, more in (
        (1, {"ai_type": run.SAMURAI}),
        (2, {}),
        (3, {}),
        (9, {"buildings": {"2:3": 1}}),
    ):
        p.step(view(tick, **more))
    p.closing()
    (file,) = tmp_path.iterdir()
    lines = run.record.read(str(file))
    assert [line["kind"] for line in lines] == ["header"] + ["event"] * 5 + [
        "decision",
        "outcome",
        "decision",
        "event",
    ]
    assert [line["name"] for line in lines if line["kind"] == "event"] == [
        "place_taking",
        "place_taken",
        "keep_found",
        "trees_read",
        "costs_read",
        "game_closed",
    ]
    assert lines[0]["game"] == GAME and [place["place"] for place in lines[0]["places"]] == [1, 2]


def test_the_starter_gives_her_a_journal_for_the_records_of_this_game(monkeypatch, tmp_path):
    happened = starter_run(monkeypatch, tmp_path, [(view(1, screen=41), 1)])
    journal = happened["journal"]
    assert journal.folder == str(tmp_path / "matches")
    assert journal.game == dict(GAME, folder=str(tmp_path)) and journal.commit == "abc1234"
    assert journal.now().tzinfo is datetime.timezone.utc
    assert journal.new_id() != journal.new_id()


def test_when_the_game_ends_she_closes_the_record_before_her_last_line(monkeypatch, tmp_path):
    happened = starter_run(monkeypatch, tmp_path, [(view(1, screen=41), 1)])
    last = happened["said"][happened["said_before_closing"] :]
    assert last == ["Das Spiel ist beendet. SamurAI hört auf."]


def test_the_game_is_described_from_the_list_of_instances(monkeypatch, tmp_path):
    from selfaware.game.ucp import instanzen

    # the list's note on an instance's mod is German free text: it must not get into a record
    entry = {"name": "team-liga", "mod": "keine (nur villagestudio)", "nummer": 2}
    monkeypatch.setattr(instanzen, "eintrag", lambda wahl=None: entry)
    (tmp_path / run.record.EXE).write_bytes(b"x" * 5)
    game = run.game_description(str(tmp_path))
    assert (game["instance"], game["exe_bytes"]) == ("team-liga", 5)
    assert "keine" not in str(game) and "mod" not in game


def test_the_commit_she_runs_from_is_asked_of_git(monkeypatch):
    class Answer:
        stdout = "abc1234\n"

    asked = []
    monkeypatch.setattr(
        run.subprocess, "run", lambda command, **how: asked.append(command) or Answer
    )
    assert run.commit() == "abc1234"
    assert asked[0][:2] == ["git", "-C"] and asked[0][-2:] == ["rev-parse", "HEAD"]


def test_without_git_she_runs_and_names_no_commit(monkeypatch):
    def no_git(command, **how):
        raise OSError("git is not installed")

    monkeypatch.setattr(run.subprocess, "run", no_git)
    assert run.commit() is None
