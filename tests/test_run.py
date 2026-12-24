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
SEED = 1798114976  # source: the mark of the probe match started 24.12.2026 13:22:56 (SAI_2026-12-24_probe_partie-kennzeichen.txt)
OTHER_SEED = 1798050411  # source: the mark of the Rat match of 23.12.2026 19:26:51 (the same probe)
GONE = -1  # source: measured 24.12.2026 - the human entry of a computer place, and of any place after a load
HERS = (run.SAMURAI, run.HER_COMPUTER)  # (AI type, computer player) of the place that shows SamurAI
RATS = (2, 1)  # source: measured 24.12.2026 - the Rat's place read AI type 2 and computer player 1
HUMANS = (0, 0)  # source: measured 24.12.2026 - the human's place
NOBODY = (0, 0)  # with the entry gone: what her older three-write take-over read after a load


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
            for w in (
                "poke",
                "gebaeude",
                "kosten",
                "rohstoffkarte",
                "platzsuche",
                "baue",
                "lagebild",
            )
            if w in c
        ][0]
        if word == "platzsuche" and self.silent.get("wide") and c[word]["r"] > hands.BRIDGE_RADIUS:
            return ["[villagestudio]: QUITTUNG 1"]
        if self.silent.get(word, 0) > 0:
            self.silent[word] -= 1
            return ["[villagestudio]: QUITTUNG 1"]
        if word == "poke":
            return ["[villagestudio]: POKE 0x%08X: 17 -> %d" % (c["poke"], c["wert"])]
        if word == "lagebild":
            return [
                "[villagestudio]: LAGEBILD Tick 9: 2 Einheiten, 1 Gebaeude, 0 Bodenfeuer -> abzug/lagebild.txt"
            ]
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
    entry=1,
    sits=HERS,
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
    seed=SEED,
    kept=0,
):
    """A view of the eye with two castles: a human on place 1, and on place 2 whoever `sits` there, as (AI type,
    computer player), with its human entry: 1 (the default) is a computer place she holds, GONE one whose built-in
    computer player plays. `seed` is the mark of the match, `kept` how often the eye has put a seat back."""
    units = {"2:1": peasants, "1:1": 4}
    units.update(workers or {})
    built = {"2:%d" % keep: her_keeps, "1:%d" % keep: 1}
    built.update(buildings or {})
    you = {
        "slot": 1,
        "ai_type": 0,
        "current_ai": 0,
        "human_entry": 1,
        "goods": [0, 50] + [0] * 22,
        "population": 4,
        "housing": 10,
    }
    her = {
        "slot": 2,
        "ai_type": sits[0],
        "current_ai": sits[1],
        "human_entry": entry,
        "goods": [0, wood] + [0] * 22,
        "population": population,
        "housing": housing,
    }
    return {
        "tick": tick,
        "view": screen,
        "map": map_name,
        "seed": seed,
        "seats_kept": kept,
        "players": [you, her],
        "units": units,
        "buildings": built,
    }


def player(bridge, **more):
    said = []
    p = run.Player(bridge, TABLE, lambda name: TREES, said.append, **more)
    return p, said


def taken_over(bridge, **more):
    """She has come into a fresh match and holds place 2: the game showed her there, she wrote its entry, the eye
    confirmed it."""
    p, said = player(bridge, **more)
    p.step(view(1, entry=GONE))
    p.step(view(2))
    return p, said


def test_she_takes_the_place_that_shows_samurai_by_one_write_and_repeats_it_until_the_eye_confirms():
    bridge = Bridge()
    p, said = player(bridge)
    p.step(view(1, entry=GONE))
    assert bridge.pokes() == [0x0191DE18]
    assert not p.sat
    p.step(view(2, entry=GONE))
    assert bridge.pokes() == [0x0191DE18] * 2
    assert not p.sat and not bridge.builds()
    p.step(view(3))
    assert p.sat and p.slot == 2
    assert len([line for line in said if "übernimmt" in line]) == 1
    assert "Platz 2 übernommen (im Spiel bestätigt)." in said


def test_a_place_the_eye_in_the_game_has_already_made_hers_needs_no_write_of_her_own():
    # with her starter running, the eye puts the entry in at the first tick of the match (ai/eye/eye.lua, keep_seats)
    bridge = Bridge()
    p, said = player(bridge)
    p.step(view(1, kept=1))
    assert bridge.pokes() == [] and p.sat
    assert "Platz 2 übernommen (im Spiel bestätigt)." in said


def test_a_take_over_that_got_no_answer_is_tried_again_at_the_next_view():
    bridge = Bridge(silent={"poke": 1})
    p, said = player(bridge)
    with pytest.raises(hands.NoAnswer):
        p.step(view(1, entry=GONE))
    assert not p.sat
    p.step(view(2, entry=GONE))
    assert bridge.pokes() == [0x0191DE18] * 2
    p.step(view(3))
    assert p.sat


def test_in_a_match_without_her_she_sends_nothing_and_asks_for_her_place_once():
    bridge = Bridge()
    p, said = player(bridge)
    for tick in (1, 2, 3):
        p.step(view(tick, entry=GONE, sits=RATS))
    assert bridge.sent == []
    asking = [line for line in said if "Ich finde meinen Platz in dieser Partie nicht" in line]
    assert asking == [
        "Ich finde meinen Platz in dieser Partie nicht. Sag mir den Platz, dann übernehme ich ihn. Bis dahin schaue "
        "ich nur zu."
    ]


def test_with_two_samurais_she_plays_the_first_place_and_says_so_once():
    bridge = Bridge()
    p, said = player(bridge)
    both = view(1, entry=GONE)
    both["players"][0].update(ai_type=HERS[0], current_ai=HERS[1], human_entry=GONE)
    p.step(both)
    p.step(both)
    assert set(bridge.pokes()) == {0x0191DE10 + 4}
    assert len([line for line in said if "2 SamurAIs" in line]) == 1


def without_the_places_fields(old):
    for place in old["players"]:
        del place["human_entry"], place["current_ai"]


def without_the_mark(old):
    del old["seed"]


@pytest.mark.parametrize("older", [without_the_places_fields, without_the_mark])
def test_a_view_of_an_older_eye_is_not_played_with_and_she_says_so_once(older):
    # the eye of before 24.12.2026 names neither the entry of a place nor the mark of the match
    bridge = Bridge()
    p, said = player(bridge)
    for tick in (1, 2, 3):
        old = view(tick, entry=GONE)
        older(old)
        p.step(old)
    assert bridge.sent == []
    assert len([line for line in said if "älterer Stand von eye.lua" in line]) == 1


@pytest.mark.parametrize("sits", [RATS, HERS])
def test_a_place_daniel_named_is_taken_whoever_the_computer_player_there_is(sits):
    # measured 24.12.2026: with the entry written, the Rat built nothing more
    bridge = Bridge()
    p, said = player(bridge, slot=2)
    p.step(view(700, entry=GONE, sits=sits))
    assert bridge.pokes() == [0x0191DE18] and not bridge.builds()
    p.step(view(701, sits=sits))
    assert p.sat and p.how == "told"
    p.step(view(702, sits=sits))
    assert [b["mapper"] for b in bridge.builds()] == [51]


def test_a_humans_place_daniel_named_is_played_without_any_write():
    bridge = Bridge()
    p, said = player(bridge, slot=2)
    p.step(view(700, sits=HUMANS))
    p.step(view(701, sits=HUMANS))
    assert bridge.pokes() == []
    assert (
        "SamurAI spielt Platz 2. Dort sitzt kein Computerspieler; es war nichts umzustellen."
        in said
    )
    assert [b["mapper"] for b in bridge.builds()] == [51]


def test_the_place_daniel_named_wins_over_the_one_that_shows_samurai():
    bridge = Bridge()
    p, said = player(bridge, slot=1)
    p.step(view(1, entry=GONE))
    assert p.slot == 1 and p.how == "told" and bridge.pokes() == []


@pytest.mark.parametrize("entry, sits", [(GONE, NOBODY), (1, (0, 16)), (GONE, (17, 17)), (7, RATS)])
def test_a_place_that_reads_as_neither_a_humans_nor_a_computer_players_is_left_alone(entry, sits):
    # a save of her older three-write take-over reads so after a load; and where the eye's addresses do not fit a game,
    # the three fields do not agree. Nothing is written there.
    bridge = Bridge()
    p, said = player(bridge, slot=2)
    for tick in (9000, 9001):
        p.step(view(tick, entry=entry, sits=sits))
    assert bridge.sent == []
    refusing = [line for line in said if "weder der Platz eines Menschen noch" in line]
    assert refusing == [
        "Platz 2 ist für das Spiel weder der Platz eines Menschen noch der eines Computerspielers. Ich schreibe nichts "
        "und schaue nur zu."
    ]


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


def test_a_place_without_a_keep_is_not_taken_and_a_keep_that_is_lost_stops_her():
    bridge = Bridge()
    p, said = player(bridge)
    for tick in (1, 2):
        p.step(view(tick, entry=GONE, her_keeps=0))
    assert (
        bridge.sent == [] and p.home is None
    )  # nothing is asked or written for a castle that is not there
    assert len([line for line in said if "keinen Bergfried" in line]) == 1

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
        p.step(view(1, entry=GONE, keep=keep))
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
    p.step(view(1, entry=GONE))  # the next match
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
    p.step(view(1, entry=GONE, sits=RATS, seed=OTHER_SEED))  # a match without her
    assert p.slot is None and p.order is None and p.home is None
    p.step(view(2, entry=GONE, sits=RATS, seed=OTHER_SEED, map_name="B"))
    assert len(bridge.builds()) == 1


@pytest.mark.parametrize(
    "then",
    [
        {"tick": 2, "seed": OTHER_SEED},  # another match, also when its tick is the higher one
        {"tick": 900, "seed": OTHER_SEED},
        {"tick": 900, "map_name": "B"},
        {"tick": 1},  # the same match at an earlier tick: it was loaded
    ],
)
def test_another_mark_another_map_or_an_earlier_tick_is_a_match_she_comes_into_anew(then):
    bridge = Bridge()
    p, said = taken_over(bridge)
    p.step(view(3))
    p.step(view(4, wood=47, buildings={"2:3": 1}))
    assert p.trees is not None and p.cost
    tick = then.pop("tick")
    # her seat reads as held there too: the tick, the map or the mark alone tell
    p.step(view(tick, **then))
    assert len([line for line in said if line.startswith("Gefecht auf der Karte")]) == 2
    assert p.trees is None and p.order is None and not p.cost


def test_a_seat_the_eye_put_back_while_she_sat_is_a_load_and_she_comes_into_the_match_anew():
    # the same tick, map, mark and screen as before: a save loaded at the very tick it was made. Only a load takes the
    # entry away, so the eye's count is the sign.
    bridge = Bridge()
    p, said = taken_over(bridge)
    p.step(view(3))
    assert p.order is not None
    p.step(view(3, kept=1))
    assert len([line for line in said if line.startswith("Gefecht auf der Karte")]) == 2
    assert p.order is None and p.sat


def test_a_seat_that_is_gone_while_she_sat_is_a_load_too_and_she_writes_it_again():
    # the eye did not put it back (no order held, or a place the record gave her): she does it herself
    bridge = Bridge()
    p, said = taken_over(bridge)
    p.step(view(3))
    pokes = len(bridge.pokes())
    p.step(view(3, entry=GONE))
    assert len(bridge.pokes()) == pokes + 1 and not p.sat
    assert len([line for line in said if line.startswith("Gefecht auf der Karte")]) == 2


def test_the_eyes_first_take_of_her_seat_is_no_second_coming_into_the_match():
    bridge = Bridge()
    p, said = player(bridge)
    p.step(view(1, entry=GONE))
    p.step(view(2, kept=1))
    p.step(view(3, kept=1))
    assert len([line for line in said if line.startswith("Gefecht auf der Karte")]) == 1
    assert len(bridge.builds()) == 1


def test_a_place_that_is_already_hers_and_that_daniel_named_is_played_without_a_write():
    bridge = Bridge()
    p, said = player(bridge, slot=2)
    p.step(view(200))
    p.step(view(201))
    assert not bridge.pokes()
    assert [b["mapper"] for b in bridge.builds()] == [51]


def test_a_keep_the_eye_shows_and_the_games_own_list_does_not_name_stops_her_before_she_writes_anything():
    # her addresses do not fit this game (another program, another balance). The checker's finding of 24.12.2026: she
    # looked only after she had silenced the computer player there, and nothing gave the place back.
    released = []
    # the game's list knows keeps of type 40 only; the eye shows type 41 at her place
    bridge, notes = Bridge(keep=40), Notes()
    p, said = player(
        bridge, journal=notes, release=lambda: released.append("the order for the eye")
    )
    p.step(view(1, entry=GONE))
    asked = len(bridge.sent)
    for tick in (2, 3, 4):
        p.step(view(tick, entry=GONE))
    assert bridge.pokes() == [] and bridge.builds() == [] and bridge.searches() == []
    assert len(bridge.sent) == asked  # and she does not ask that game again at every view
    assert notes.events() == ["eye_mismatch"] and released == ["the order for the eye"]
    telling = [line for line in said if line.startswith("Auge und Spiel widersprechen sich")]
    assert telling == [
        "Auge und Spiel widersprechen sich: Das Auge zeigt auf Platz 2 einen Bergfried, die Liste des Spiels nennt dort "
        "keinen. Ich spiele in diesem Spiel nicht."
    ]


def test_in_a_game_she_does_not_play_a_place_the_eye_made_hers_goes_back_to_its_computer_player():
    # with her starter's order held, the eye in the game makes her place hers at the first tick - before she has looked
    released = []
    bridge, notes = Bridge(keep=40), Notes()
    p, said = player(
        bridge, journal=notes, release=lambda: released.append("the order for the eye")
    )
    p.step(view(1))  # the place reads as held
    p.step(view(2, entry=GONE))  # the eye shows it as the computer player's again
    p.step(view(3, entry=GONE))
    assert [c for c in bridge.sent if "poke" in c] == [{"poke": 0x0191DE18, "wert": -1}]
    assert "Platz 2 gebe ich dem eingebauten Computerspieler zurück." in said
    assert notes.events() == ["eye_mismatch", "place_given_back"]
    assert released and not p.leaving


def test_giving_her_place_back_is_tried_again_until_the_eye_shows_it_given_back():
    # the write can stay without an answer: the castle must not be left with nobody playing it
    bridge, notes = Bridge(keep=40, silent={"poke": 1}), Notes()
    p, said = player(bridge, journal=notes)
    with pytest.raises(hands.NoAnswer):
        p.step(view(1))
    p.step(view(2))  # still held: the write goes out again, and is answered
    p.step(view(3, entry=GONE))
    p.step(view(4, entry=GONE))
    assert [c["wert"] for c in bridge.sent if "poke" in c] == [-1, -1]
    assert said.count("Platz 2 gebe ich dem eingebauten Computerspieler zurück.") == 1
    assert notes.events() == ["eye_mismatch", "place_given_back"] and not p.leaving


def test_a_place_the_eye_still_shows_as_hers_is_written_again_but_said_and_written_down_once():
    # the eye's next view can be from before her write: the place still reads as held there
    bridge, notes = Bridge(keep=40), Notes()
    p, said = player(bridge, journal=notes)
    for tick in (1, 2):
        p.step(view(tick))
    assert [c["wert"] for c in bridge.sent if "poke" in c] == [-1, -1]
    assert said.count("Platz 2 gebe ich dem eingebauten Computerspieler zurück.") == 1
    assert notes.events() == ["eye_mismatch", "place_given_back"]


def test_a_humans_place_she_was_told_is_never_written_also_when_she_does_not_play_in_the_game():
    released = []
    bridge = Bridge(keep=40)
    p, said = player(bridge, slot=2, release=lambda: released.append("the order for the eye"))
    for tick in (1, 2):
        p.step(view(tick, sits=HUMANS))
    assert bridge.pokes() == [] and released == ["the order for the eye"]
    assert not [line for line in said if "gebe ich" in line]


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
    p.step(view(419798, entry=GONE, screen=20))
    assert bridge.sent == [] and said == []
    p.step(view(1, entry=GONE))
    assert bridge.pokes() == [0x0191DE18]
    p.step(view(2))
    p.step(view(3))
    built = len(bridge.builds())
    assert built == 1
    for tick in (4, 9000):
        p.step(view(tick, entry=GONE, screen=30))
    assert len(bridge.builds()) == built and bridge.pokes() == [0x0191DE18]


def test_an_eye_that_does_not_name_the_screen_is_not_played_with():
    bridge = Bridge()
    p, said = player(bridge)
    old = view(1, entry=GONE)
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


BRIDGE = (
    "\n".join("  if cmd.%s ~= nil then" % word for word in hands.COMMANDS)
    + "\nlocal function eyeTick()"
)


def starter_run(
    monkeypatch,
    tmp_path,
    views,
    argv=(),
    game=((4711, "game handle"),),
    fails=(),
    bridge=BRIDGE,
    seats_fail=False,
):
    """The starter's own loop (run.main) against stand-ins for Windows, the start check, the tool and the player.
    `views` is what each read of the eye's file gives, as (view, written): the first one before the loop, then one per
    wake-up. `written` stands for the file's time stamp - the same number means the same write of the eye. None stands
    for a read that fell into the eye's swap of the file. After the last read the game ends. `argv` is what she is
    started with. `game` is what the start check answers each time it is asked for the game's process; its last answer
    is repeated. `fails` are the ticks whose view the player cannot take. `bridge` is the text of the game's logik.lua,
    None for a game without one. With `seats_fail` the order for the eye cannot be written. Returns what happened."""
    from selfaware.game.ucp import shc

    happened = {"said": [], "stepped": [], "channel": [], "at_exit": [], "emptied": 0, "started": 0}
    happened["seats"] = []
    reads = iter(views)
    processes = list(game)
    (tmp_path / "ucp" / "villagestudio").mkdir(parents=True)  # the bridge's folder in the game
    if bridge is not None:
        (tmp_path / "ucp" / "villagestudio" / "logik.lua").write_text(bridge, encoding="utf-8")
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
            happened["since"] = more.get("since")
            happened["snapshot_ticks"] = more.get("snapshot_ticks")
            happened["release"] = more.get("release")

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

    def hold_seats(folder, slot):
        if seats_fail:
            raise OSError("the folder is read-only")
        happened["seats"].append(("held", slot, "games started before: %d" % happened["started"]))
        return ["the held file"]

    def release_seats(held, folder):
        happened["seats"].append(("released", list(held)))
        del held[:]

    monkeypatch.setattr(run, "load", load)
    monkeypatch.setattr(run, "say", happened["said"].append)
    monkeypatch.setattr(run, "only_one", lambda name: "lock handle")
    monkeypatch.setattr(run, "building_table", lambda: TABLE)
    monkeypatch.setattr(run, "read_eye", lambda path: next(reads) or (None, None))
    monkeypatch.setattr(run, "Player", Watcher)
    monkeypatch.setattr(run, "MATCHES", str(tmp_path / "matches"))  # no record goes into the repo
    monkeypatch.setattr(run, "game_description", lambda base: dict(GAME, folder=base))
    monkeypatch.setattr(run, "commit", lambda: "abc1234")
    monkeypatch.setattr(run, "hold_seats", hold_seats)
    monkeypatch.setattr(run, "release_seats", release_seats)
    monkeypatch.setattr(
        run.atexit, "register", lambda call, *args: happened["at_exit"].append(lambda: call(*args))
    )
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
A_MENU = [(view(1, screen=41), 1)]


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


@pytest.mark.parametrize("argv", [[], ["--slot", "2"]])
def test_the_view_that_lies_in_the_file_at_her_start_is_never_taken_for_the_running_match(
    monkeypatch, tmp_path, argv
):
    # measured in the game on 24.12.2026 (SAI_2026-12-24_probe_uebernahme-neu.txt, step 11): started with a place, she
    # took the last view of the game run before (tick 1400) for the match and sent her take-over into a starting game
    views = [(view(1400), 1), (view(1400), 1), (view(1, screen=41), 2), (view(700), 3)]
    happened = starter_run(monkeypatch, tmp_path, views, argv=argv)
    assert happened["stepped"] == [(1, "A", 41), (700, "A", 14)]


def test_the_place_she_is_started_with_reaches_the_player(monkeypatch, tmp_path):
    happened = starter_run(monkeypatch, tmp_path, A_MENU, argv=["--slot", "2"])
    assert happened["slot"] == 2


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
    core.writeInteger = memory.__setitem__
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
    """Stands in for the journal: keeps what she writes down, in order. `known` are the lines of the record she has of
    a match, by the match's mark."""

    def __init__(self, known=None):
        self.lines = []
        self.known = known or {}

    def find(self, seed, map_name=None):
        self.asked = (seed, map_name)
        return ("the record", self.known[seed]) if seed in self.known else None

    def enter(self, view, places):
        header = {"map": view.get("map"), "seed": view.get("seed"), "tick": view["tick"]}
        self.lines.append(("header", dict(header, places=places)))

    def resume(self, path, lines, tick, parent):
        self.grew_out_of = parent
        self.lines.append(("event", {"tick": tick, "name": "resumed"}))

    def note(self, kind, **fields):
        self.lines.append((kind, fields))

    def close(self):
        self.lines.append(("closed", {}))

    def of(self, kind):
        return [fields for of_kind, fields in self.lines if of_kind == kind]

    def events(self):
        return [fields["name"] for fields in self.of("event")]


def test_entering_a_match_is_written_down_with_its_mark_and_the_places_that_hold_a_keep():
    notes = Notes()
    p, said = player(Bridge(), journal=notes)
    p.step(view(1, entry=GONE, screen=41))  # a menu is no match: nothing to write down
    assert notes.lines == []
    p.step(view(1, entry=GONE))
    you = {"place": 1, "ai_type": 0, "population": 4, "housing": 10}
    her = {"place": 2, "ai_type": run.SAMURAI, "population": 4, "housing": 10}
    header = {"map": "A", "seed": SEED, "tick": 1, "places": [you, her]}
    assert notes.lines[0] == ("header", header)


def test_a_place_without_a_keep_is_not_named_in_the_header():
    notes = Notes()
    p, said = player(Bridge(), journal=notes)
    p.step(view(1, her_keeps=0))
    assert [place["place"] for place in notes.of("header")[0]["places"]] == [1]


def test_taking_her_place_is_written_down_when_she_sends_it_and_when_the_eye_confirms_it():
    notes = Notes()
    p, said = player(Bridge(), journal=notes)
    for tick, entry in ((1, GONE), (2, GONE), (3, 1)):
        p.step(view(tick, entry=entry))
    taken = {"human_entry": 1, "current_ai": run.HER_COMPUTER}
    assert [event for event in notes.of("event") if event["name"].startswith("place_")] == [
        {"tick": 1, "name": "place_taking", "place": 2, "how": "shown"},
        dict(taken, tick=3, name="place_taken", place=2, how="shown"),
    ]


def test_a_match_without_her_is_written_down_and_that_she_did_not_find_her_place_once():
    # also a match she only watches gets its record (Daniel 24.12.2026: "Sie sollte immer mitschreiben")
    notes = Notes()
    p, said = player(Bridge(), journal=notes)
    for tick in (1, 2, 3):
        p.step(view(tick, entry=GONE, sits=RATS))
    assert len(notes.of("header")) == 1
    assert notes.of("event") == [{"tick": 1, "name": "place_unknown"}]


def test_a_place_daniel_named_is_written_down_as_told():
    notes = Notes()
    p, said = player(Bridge(), slot=2, journal=notes)
    p.step(view(7, sits=HUMANS))
    taken = {"tick": 7, "name": "place_taken", "place": 2, "how": "told"}
    assert [event for event in notes.of("event") if event["name"] == "place_taken"] == [
        dict(taken, human_entry=1, current_ai=0)
    ]


def test_a_place_she_refuses_is_written_down_once():
    notes = Notes()
    p, said = player(Bridge(), slot=2, journal=notes)
    for tick in (9000, 9001):
        p.step(view(tick, entry=GONE, sits=NOBODY))
    refused = {"tick": 9000, "name": "place_refused", "place": 2, "how": "told"}
    assert notes.of("event") == [refused]


def test_leaving_the_match_screen_is_written_down_once_with_the_last_tick_of_the_match():
    notes = Notes()
    p, said = taken_over(Bridge(), journal=notes)
    for tick in (500, 501):
        p.step(view(tick, screen=41))
    assert [e for e in notes.of("event") if e["name"] == "match_left"] == [
        {"tick": 2, "name": "match_left"}
    ]


# --- coming into a match that was under way: with her record of it, and without ---

TAKEN = {"kind": "event", "tick": 2, "name": "place_taken", "place": 2, "how": "shown"}


def lines_of(*more):
    """A record of the match with the mark SEED: its header, her place taken at tick 2, and what else is given."""
    header = {"kind": "header", "seed": SEED, "tick": 1, "map": "A"}
    return [header, TAKEN] + list(more)


def decision(tick, answer, place, wanted="BT_WOODCUTTERSHUT", have=0):
    numbers = {"have": dict.fromkeys(TABLE, 0)}
    numbers["have"][wanted] = have
    spot = None if place is None else list(place)
    return {
        "kind": "decision",
        "tick": tick,
        "wanted": wanted,
        "because": numbers,
        "place": spot,
        "answer": answer,
    }


def outcome(tick, order_tick, result, place, wanted="BT_WOODCUTTERSHUT"):
    return {
        "kind": "outcome",
        "tick": tick,
        "order_tick": order_tick,
        "wanted": wanted,
        "place": list(place),
        "result": result,
    }


def test_a_match_she_sees_from_its_start_is_taken_without_a_word_about_a_record():
    notes = Notes()
    p, said = taken_over(
        Bridge(), journal=notes, since=SEED - 60
    )  # she watched before the match was started
    assert not [line for line in said if "Aufzeichnung" in line]
    assert "no_record" not in notes.events()


def test_a_match_that_was_under_way_and_has_no_record_is_taken_and_she_says_so():
    # Daniel 24.12.2026: "Uahc übernehmen können wenn sie keine vorigen spiele kennt aber das laut sagen"
    notes = Notes()
    bridge = Bridge()
    p, said = player(
        bridge, journal=notes, since=SEED + 60
    )  # the match was started before she watched
    for tick in (8960, 8961):
        p.step(view(tick))
    telling = [line for line in said if "Aufzeichnung" in line]
    assert telling == [
        "Zu dieser Partie habe ich keine Aufzeichnung. Ich übernehme Platz 2 und fange mit dem an, was dasteht."
    ]
    assert notes.events()[:3] == ["keep_found", "place_taken", "no_record"]
    assert len(notes.of("header")) == 1 and [b["mapper"] for b in bridge.builds()] == [51]


def test_a_match_she_left_and_comes_back_into_without_its_record_is_under_way_too():
    # she saw its start, but nothing was written down (no journal): coming back, she starts from what stands
    p, said = taken_over(Bridge(), since=SEED - 60)
    p.step(view(500, screen=41))
    p.step(view(300))
    assert len([line for line in said if "keine Aufzeichnung" in line]) == 1


def test_with_the_record_of_the_match_she_goes_on_in_it_and_writes_no_second_header():
    notes = Notes({SEED: lines_of()})
    p, said = player(Bridge(), journal=notes, since=SEED + 60)
    p.step(view(8960))
    assert "Diese Partie kenne ich aus meiner Aufzeichnung. Ich spiele Platz 2 weiter." in said
    assert notes.of("header") == [] and notes.events()[:3] == [
        "resumed",
        "keep_found",
        "place_taken",
    ]
    assert not [line for line in said if "keine Aufzeichnung" in line or "geladen" in line]


def test_a_match_that_stood_further_once_was_loaded_and_she_says_so():
    # the record tells of tick 9000; the match now stands at 8960
    record_of_it = lines_of(decision(9000, "refused", (101, 100)))
    notes = Notes({SEED: record_of_it})
    p, said = player(Bridge(), journal=notes)
    p.step(view(8960))
    assert (
        "Diese Partie wurde geladen. Ich habe Platz 2 wieder als besetzt eingetragen und spiele weiter."
        in said
    )


def test_a_loaded_match_on_a_humans_place_is_said_without_an_entry_she_did_not_write():
    taken = dict(TAKEN, how="told")
    record_of_it = [lines_of()[0], taken, decision(9000, "refused", (101, 100))]
    p, said = player(Bridge(), slot=2, journal=Notes({SEED: record_of_it}))
    p.step(view(8960, sits=HUMANS))
    assert "Diese Partie wurde geladen. Ich spiele Platz 2 weiter." in said


def test_coming_back_into_a_match_she_left_at_a_later_tick_is_a_load_also_when_the_record_ends_earlier():
    notes = Notes({SEED: lines_of()})
    p, said = taken_over(
        Bridge(), journal=Notes()
    )  # she is in the match, its record is not found yet
    p.step(view(700))
    p.journal = notes
    p.step(view(500))
    assert len([line for line in said if line.startswith("Diese Partie wurde geladen.")]) == 1


def test_the_record_gives_her_back_a_computer_players_place_she_held():
    # she had taken the Rat's place because Daniel named it; the match is loaded and nobody names the place again
    taken = dict(TAKEN, how="told")
    notes = Notes({SEED: [lines_of()[0], taken]})
    bridge = Bridge()
    p, said = player(bridge, journal=notes)
    p.step(view(8960, entry=GONE, sits=RATS))
    assert bridge.pokes() == [0x0191DE18] and p.how == "record"
    assert {"tick": 8960, "name": "place_taking", "place": 2, "how": "record"} in notes.of("event")


def test_the_record_does_not_give_her_a_humans_place():
    # she had played Daniel's place once because he named it. Loading the match, he may sit there himself.
    taken = dict(TAKEN, how="told")
    notes = Notes({SEED: [lines_of()[0], taken]})
    bridge = Bridge()
    p, said = player(bridge, journal=notes)
    p.step(view(8960, sits=HUMANS))
    assert bridge.sent == [] and p.slot is None
    assert (
        len([line for line in said if "Ich finde meinen Platz in dieser Partie nicht" in line]) == 1
    )


def test_the_place_that_shows_samurai_goes_before_the_one_the_record_names():
    # the eye in the game keeps the first place of her own kind (her starter's order): she plays that one, so that no
    # second castle is silenced for her (the checker's finding of 24.12.2026)
    record_of_it = [lines_of()[0], dict(TAKEN, place=1, how="told")]
    p, said = player(Bridge(), journal=Notes({SEED: record_of_it}))
    both = view(8960)
    both["players"][0].update(
        ai_type=RATS[0], current_ai=RATS[1]
    )  # place 1: the Rat's, held; place 2 shows SamurAI
    p.step(both)
    assert p.slot == 2 and p.how == "shown"


def test_from_the_record_she_knows_again_which_places_did_not_work():
    record_of_it = lines_of(
        decision(50, "refused", (101, 100)),
        decision(60, "queued", (102, 100)),
        outcome(95, 60, "not_built", (102, 100)),
    )
    bridge = Bridge()
    p, said = player(bridge, journal=Notes({SEED: record_of_it}))
    p.step(view(8960))
    p.step(view(8961))
    assert [(b["x"], b["y"]) for b in bridge.builds()] == [(103, 100)]


def test_from_the_record_she_knows_again_which_buildings_the_map_has_no_place_for():
    record_of_it = lines_of(
        decision(50, "no_place", None), decision(60, "no_answer", None, wanted="BT_GRANARY")
    )
    bridge = Bridge()
    p, said = player(bridge, journal=Notes({SEED: record_of_it}))
    for tick in (8960, 8961, 8962):
        p.step(view(tick))
    assert p.no_place == {"BT_WOODCUTTERSHUT", "BT_GRANARY"}
    assert not [s for s in bridge.searches() if s["mapper"] in (51, 80)]


def test_an_order_the_eye_had_not_confirmed_is_still_open_after_she_comes_back():
    # she had one hut and ordered the second; the match was saved before the eye showed it
    record_of_it = lines_of(decision(8950, "queued", (101, 100), have=1))
    notes = Notes({SEED: record_of_it})
    bridge = Bridge()
    p, said = player(bridge, journal=notes)
    for tick in (8960, 8961, 8962):
        p.step(view(tick, buildings={"2:3": 1}))
    assert (
        bridge.builds() == [] and notes.of("outcome") == []
    )  # still awaited, and not ordered a second time
    p.step(view(8970, wood=47, buildings={"2:3": 2}))
    confirmed = notes.of("outcome")[0]
    assert (confirmed["order_tick"], confirmed["result"]) == (8950, "confirmed")


def test_an_order_the_record_calls_confirmed_is_not_open_any_more():
    record_of_it = lines_of(
        decision(50, "queued", (101, 100)), outcome(70, 50, "confirmed", (101, 100))
    )
    bridge, notes = Bridge(), Notes({SEED: record_of_it})
    p, said = player(bridge, journal=notes)
    for tick in (8960, 8961):
        p.step(view(tick, buildings={"2:3": 1}))
    assert [b["mapper"] for b in bridge.builds()] == [80]  # she goes on with the granary
    assert notes.of("outcome") == []  # and the hut is not written down as confirmed a second time


def test_a_match_in_which_she_stopped_sending_stays_stopped_when_she_comes_back():
    # "Sie sendet in diesem Gefecht nichts mehr": starting her window again must not be a way around that stop
    stop = {"kind": "event", "tick": 60, "name": "stopped", "place": 2}
    record_of_it = lines_of(decision(60, "not_stamped", (101, 100)), stop)
    bridge = Bridge()
    p, said = player(bridge, journal=Notes({SEED: record_of_it}))
    for tick in (8960, 8961, 8962):
        p.step(view(tick))
    assert bridge.sent == [] and p.stopped
    assert len([line for line in said if line.startswith("HALT aus der Aufzeichnung")]) == 1


def test_a_stop_holds_for_the_match_also_when_it_is_loaded_at_a_tick_before_it():
    # which way of a match a load leads back to cannot always be told (the checker, 24.12.2026): the safe side
    stop = {"kind": "event", "tick": 600, "name": "stopped", "place": 2}
    bridge = Bridge()
    p, said = player(bridge, journal=Notes({SEED: lines_of(stop)}))
    for tick in (300, 301, 302):
        p.step(view(tick))
    assert p.stopped and bridge.sent == []


def test_what_the_record_tells_of_a_later_tick_did_not_happen_in_the_match_that_stands_now():
    # the match was loaded at tick 300: the place that was refused at tick 500 is free again in this match
    record_of_it = lines_of(decision(500, "refused", (101, 100)))
    bridge = Bridge()
    p, said = player(bridge, journal=Notes({SEED: record_of_it}))
    p.step(view(300))
    p.step(view(301))
    assert [(b["x"], b["y"]) for b in bridge.builds()] == [(101, 100)]


def test_on_another_place_than_the_record_names_she_takes_nothing_from_it():
    record_of_it = [
        lines_of()[0],
        dict(TAKEN, place=1, how="told"),
        decision(50, "refused", (101, 100)),
    ]
    bridge = Bridge()
    p, said = player(bridge, slot=2, journal=Notes({SEED: record_of_it}))
    p.step(view(8960))
    p.step(view(8961))
    assert [(b["x"], b["y"]) for b in bridge.builds()] == [(101, 100)]
    assert "Platz 2 übernommen (im Spiel bestätigt)." in said


def test_what_she_decided_while_she_held_another_place_says_nothing_about_this_one():
    # the checker's finding of 24.12.2026: place 2, then place 3 (no place there for a hut), then place 2 again - and she
    # left the hut out on place 2
    record_of_it = lines_of(
        decision(50, "refused", (101, 100)),
        dict(TAKEN, tick=400, place=3, how="told"),
        decision(450, "no_place", None),
        decision(460, "refused", (102, 100)),
        decision(470, "queued", (103, 100)),
        dict(TAKEN, tick=900),
    )
    bridge = Bridge()
    p, said = player(bridge, journal=Notes({SEED: record_of_it}))
    for tick in (8960, 8961):
        p.step(view(tick))
    assert p.no_place == set()
    assert [(b["x"], b["y"]) for b in bridge.builds()] == [
        (102, 100)
    ]  # (101,100) was refused on HER place


def test_coming_back_from_a_menu_at_the_tick_she_left_is_not_called_a_load():
    # the checker's finding of 24.12.2026: the record once reached tick 5000, the match was loaded at 1000 - and after
    # that every visit to a menu was called a load
    record_of_it = lines_of(
        decision(5000, "refused", (101, 100)),
        {"kind": "event", "tick": 1000, "name": "resumed", "segment": 2},
        dict(TAKEN, tick=1000),
        {"kind": "event", "tick": 1200, "name": "match_left"},
    )
    p, said = player(Bridge(), journal=Notes({SEED: record_of_it}))
    p.step(view(1201))
    assert "Diese Partie kenne ich aus meiner Aufzeichnung. Ich spiele Platz 2 weiter." in said
    assert not [line for line in said if "geladen" in line]


def two_ways():
    """Her record of a match: way A to tick 5000, where the game refused her (101,100) at tick 3000; the save of tick
    1000 loaded, and on way B the game refused her (102,100) at tick 1500."""
    return lines_of(
        decision(3000, "refused", (101, 100)),
        decision(5000, "no_place", None, wanted="BT_HOVEL"),
        {"kind": "event", "tick": 1000, "name": "resumed", "segment": 2, "parent": 1},
        dict(TAKEN, tick=1000),
        decision(1500, "refused", (102, 100)),
    )


def in_way_b_then(kept):
    """She is in way B of two_ways() without wood to build, the game shows a menu, and then the match stands at tick
    4500 - with the eye's count of seats it has put back at `kept` (it stood at 0)."""
    notes, bridge = Notes({SEED: two_ways()}), Bridge()
    p, said = player(bridge, journal=notes)
    for tick in (1990, 1991):
        p.step(view(tick, wood=0))
    p.step(view(1991, wood=0, screen=41))
    for tick in (4500, 4501):
        p.step(view(tick, kept=kept))
    return p, said, notes, bridge


def test_a_load_she_has_seen_to_a_tick_only_an_earlier_way_told_of_brings_that_ways_memory_back():
    # the checker's finding of 24.12.2026: an older save loaded, later a newer one - and she went on with what she had
    # written on the way of the older one
    p, said, notes, bridge = in_way_b_then(
        kept=1
    )  # the eye has put her seat back: the match was loaded
    assert notes.grew_out_of == 1
    assert (
        "Diese Partie wurde geladen. Ich habe Platz 2 wieder als besetzt eingetragen und spiele weiter."
        in said
    )
    assert [(b["x"], b["y"]) for b in bridge.builds()] == [
        (102, 100)
    ]  # (101,100) was refused on THIS way


def test_without_a_sign_of_a_load_she_goes_on_from_the_way_she_was_last_in():
    # back from a menu. An earlier way of the match told of this tick too; that alone is no sign of a load.
    p, said, notes, bridge = in_way_b_then(kept=0)
    assert notes.grew_out_of == 2
    assert not [line for line in said if "geladen" in line]
    assert [(b["x"], b["y"]) for b in bridge.builds()] == [
        (101, 100)
    ]  # (102,100) was refused on this way


def test_a_save_of_the_tick_she_last_saw_is_of_the_way_she_was_in_whatever_her_last_line_says():
    # she writes a line only when she decides something; the match she watches goes on in between
    notes, bridge = Notes({SEED: two_ways()}), Bridge()
    p, said = player(bridge, journal=notes)
    for tick in (1990, 2400):
        p.step(view(tick, wood=0))
    p.step(view(2400, wood=0, screen=41))
    p.step(
        view(2300, kept=1)
    )  # a save of tick 2300 is loaded; way A told of that tick, her lines of way B did not
    assert notes.grew_out_of == 2


def test_a_view_of_another_match_is_no_load_of_the_match_she_comes_into():
    known = [dict(lines_of()[0], seed=OTHER_SEED), TAKEN]
    p, said = player(Bridge(), journal=Notes({OTHER_SEED: known}))
    p.step(view(5000))
    p.step(view(5001))
    p.step(
        view(100, seed=OTHER_SEED)
    )  # the next match, at an earlier tick than the last one stood at
    assert "Diese Partie kenne ich aus meiner Aufzeichnung. Ich spiele Platz 2 weiter." in said
    assert not [line for line in said if "geladen" in line]


def test_a_load_to_the_very_tick_she_left_at_is_still_said_as_a_load():
    # the record cannot show it: the match stands where the part she was in left it. The eye's count can.
    p, said = player(Bridge(), journal=Notes({SEED: lines_of()}))
    for tick in (300, 301):
        p.step(view(tick, wood=0))
    p.step(view(301, wood=0, screen=41))
    p.step(view(301, kept=1))
    assert (
        "Diese Partie wurde geladen. Ich habe Platz 2 wieder als besetzt eingetragen und spiele weiter."
        in said
    )


@pytest.mark.parametrize(
    "broken",
    [
        {
            "kind": "event",
            "tick": "früh",
            "name": "resumed",
            "segment": 2,
        },  # a tick that is no number
        ["no", "line", "at", "all"],
    ],
)
def test_a_record_she_cannot_read_does_not_keep_her_from_the_match(broken):
    # the checker's finding of 24.12.2026: with such a record she came into the match anew at every view and never played
    notes = Notes({SEED: lines_of(broken)})
    bridge = Bridge()
    p, said = player(bridge, journal=notes)
    for tick in (8960, 8961, 8962):
        p.step(view(tick))
    assert len([line for line in said if line.startswith("Gefecht auf der Karte")]) == 1
    assert (
        len(
            [
                line
                for line in said
                if line.startswith("Die Aufzeichnung dieser Partie kann ich nicht lesen")
            ]
        )
        == 1
    )
    assert len(notes.of("header")) == 1 and [b["mapper"] for b in bridge.builds()] == [51]


def test_a_record_whose_decisions_she_cannot_read_gives_her_nothing_and_she_plays_from_what_stands():
    spoiled = {"kind": "decision", "tick": 50, "wanted": "BT_HOVEL"}  # no answer in it
    bridge = Bridge()
    p, said = player(
        bridge, journal=Notes({SEED: lines_of(decision(40, "refused", (101, 100)), spoiled)})
    )
    for tick in (8960, 8961):
        p.step(view(tick))
    assert len([line for line in said if "nicht ganz lesen" in line]) == 1
    assert [(b["x"], b["y"]) for b in bridge.builds()] == [
        (101, 100)
    ]  # nothing is taken from a record read in part


def test_she_looks_for_the_record_of_the_match_with_its_mark_and_its_map():
    notes = Notes()
    p, said = player(Bridge(), journal=notes)
    p.step(view(1, entry=GONE, map_name="Close Encounters"))
    assert notes.asked == (SEED, "Close Encounters")


def test_what_she_finds_at_her_place_is_written_down_once():
    notes = Notes()
    p, said = taken_over(Bridge(), journal=notes)
    p.step(view(3))
    p.step(view(4))
    found = [e for e in notes.of("event") if e["name"] not in ("place_taking", "place_taken")]
    costs = {"BT_WOODCUTTERSHUT": 3, "BT_GRANARY": 5, "BT_APPLEFARM": 5, "BT_HOVEL": 6}
    assert found == [
        {  # her keep is looked for first, before anything is written into the game
            "tick": 1,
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
    p, said = player(Bridge(), journal=notes)
    for tick in (1, 2, 3):
        p.step(view(tick, entry=GONE, her_keeps=0))
    assert notes.events() == ["no_keep"]

    notes = Notes()
    p, said = taken_over(Bridge(), journal=notes)
    p.step(view(5))
    p.step(view(6, her_keeps=0))
    p.step(view(7, her_keeps=0))
    assert notes.events().count("keep_lost") == 1 and "no_keep" not in notes.events()


def test_the_end_of_the_game_is_the_last_line_of_the_match_she_was_in():
    notes = Notes()
    p, said = player(Bridge(), journal=notes)
    p.closing()  # no match yet: nothing to write down
    assert notes.of("event") == []
    p.step(view(1, entry=GONE))
    p.step(view(8))
    p.closing()
    assert notes.lines[-2:] == [("event", {"tick": 8, "name": "game_closed"}), ("closed", {})]


def test_a_match_she_plays_gives_a_record_that_reads_back(tmp_path):
    # the real journal and the real file: every line she writes has to pass the record's own list of names
    said = []
    journal = run.record.Journal(
        str(tmp_path), GAME, lambda: WHEN, lambda: "0123abcd4567", said.append, "abc1234"
    )
    p = run.Player(Bridge(), TABLE, lambda name: TREES, said.append, journal=journal)
    for tick, more in (
        (1, {"entry": GONE}),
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
        "keep_found",
        "place_taking",
        "place_taken",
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


# --- before she plays in a game, and the order she gives the eye there ---


@pytest.mark.parametrize("word", hands.COMMANDS)
def test_in_a_game_whose_bridge_lacks_one_of_her_commands_she_says_which_and_does_not_play(
    monkeypatch, tmp_path, word
):
    # Daniel 24.12.2026: "fixe dass es auch bei anderen balances funtkioniert nicht nur team liga"
    older = BRIDGE.replace("cmd.%s ~= nil" % word, "cmd.something_else ~= nil")
    happened = starter_run(monkeypatch, tmp_path, A_MENU, game=NO_GAME_YET, bridge=older)
    assert (
        "Dieses Spiel versteht den Befehl „%s“ nicht. Ich spiele hier nicht." % word
        in happened["said"]
    )
    assert happened["code"] == 1
    # and nothing was touched there: no start, no order for the eye, no place at the command channel
    assert (happened["started"], happened["seats"], happened["channel"]) == (0, [], [])


def test_in_a_game_whose_bridge_does_not_load_the_eye_she_does_not_play(monkeypatch, tmp_path):
    # measured 24.12.2026: Daniel's own game on the laptop has a bridge of 08.11. with her commands, but no eye
    blind = BRIDGE.replace("eyeTick", "tick")
    happened = starter_run(monkeypatch, tmp_path, A_MENU, game=NO_GAME_YET, bridge=blind)
    assert happened["said"][-1] == (
        "Die Brücke dieses Spiels lädt das Auge nicht (ai/eye/install.py baut es ein). Ich spiele hier nicht."
    )
    assert (happened["code"], happened["started"], happened["seats"]) == (1, 0, [])


def test_in_a_game_folder_without_a_bridge_she_does_not_play(monkeypatch, tmp_path):
    happened = starter_run(monkeypatch, tmp_path, A_MENU, game=NO_GAME_YET, bridge=None)
    assert happened["said"][-1].startswith("In diesem Spielordner liegt keine Brücke (")
    assert happened["said"][-1].endswith("logik.lua fehlt). Ich spiele hier nicht.")
    assert (happened["code"], happened["started"], happened["seats"]) == (1, 0, [])


def test_she_gives_the_eye_her_order_before_the_game_is_started_and_takes_it_back_when_the_game_ends(
    monkeypatch, tmp_path
):
    happened = starter_run(monkeypatch, tmp_path, A_MENU, game=NO_GAME_YET)
    assert happened["seats"] == [
        ("held", None, "games started before: 0"),
        ("released", ["the held file"]),
    ]
    assert happened["started"] == 1


def test_her_order_is_also_taken_back_when_she_ends_another_way(monkeypatch, tmp_path):
    # she can end without the game having ended (her window is closed with a key, an error): what is registered for
    # her end lets the order go - handed the very thing she holds
    happened = starter_run(monkeypatch, tmp_path, A_MENU, game=NO_GAME_YET)
    for at_her_end in happened["at_exit"]:
        at_her_end()
    assert happened["seats"][1:] == [("released", ["the held file"]), ("released", [])]


def test_started_with_a_place_she_names_that_place_to_the_eye_and_says_which_she_plays(
    monkeypatch, tmp_path
):
    happened = starter_run(monkeypatch, tmp_path, A_MENU, argv=["--slot", "3"])
    assert happened["seats"][0][:2] == ("held", 3)
    assert "SamurAI wartet auf ein Gefecht und spielt dort Platz 3." in happened["said"]


def test_an_order_she_cannot_give_the_eye_is_said_and_she_plays_all_the_same(monkeypatch, tmp_path):
    views = [(view(1, screen=41), 1), (view(5), 2)]
    happened = starter_run(monkeypatch, tmp_path, views, seats_fail=True)
    telling = [line for line in happened["said"] if "meinen Platz nicht nennen" in line]
    assert telling == [
        "Ich kann dem Auge im Spiel meinen Platz nicht nennen (the folder is read-only). Nach einem Laden trage ich ihn "
        "selbst wieder ein; bis dahin spielt dort kurz der eingebaute Computerspieler."
    ]
    assert happened["stepped"] == [(5, "A", 14)] and happened["code"] == 0


def test_the_order_names_the_place_daniel_told_her_or_else_the_first_place_of_her_own_kind():
    assert run.seat_order(3) == "3:*"
    assert run.seat_order(None) == "*:%d" % run.HER_COMPUTER


def test_the_player_gets_the_second_from_which_she_has_been_watching(monkeypatch, tmp_path):
    clock = iter([1798114000.75])
    monkeypatch.setattr(run.time, "time", lambda: next(clock))
    happened = starter_run(monkeypatch, tmp_path, A_MENU)
    assert happened["since"] == 1798114000


def test_another_game_than_the_base_game_is_named_when_she_is_started(monkeypatch, tmp_path):
    monkeypatch.setenv("SHC_INSTANZ", "vanilla")
    starter_run(monkeypatch, tmp_path, A_MENU, argv=["--instance", "team-liga"])
    assert (
        os.environ["SHC_INSTANZ"] == "team-liga"
    )  # where the tool reads the instance at every call


windows_only = pytest.mark.skipif(
    sys.platform != "win32", reason="who holds a file is Windows' part"
)


@windows_only
def test_the_order_she_holds_can_be_read_by_others_but_not_written_until_she_lets_go(tmp_path):
    held = run.hold_seats(str(tmp_path), None)
    file = tmp_path / run.SEATS
    try:
        assert file.read_text(encoding="ascii") == "*:%d" % run.HER_COMPUTER
        with pytest.raises(PermissionError) as refused:
            open(file, "r+")
        assert refused.value.errno == 13  # what the eye looks for (ai/eye/eye.lua DENIED)
    finally:
        run.release_seats(held, str(tmp_path))
    assert not file.exists() and held == []
    other = os.open(
        str(tmp_path / "another file"), os.O_CREAT | os.O_RDWR
    )  # may get the number her file had
    try:
        run.release_seats(held, str(tmp_path))  # a second time: it closes nothing
        os.write(other, b"still open")
    finally:
        os.close(other)


@windows_only
def test_the_real_eye_follows_her_order_while_she_holds_it_and_not_one_that_is_left_over(
    tmp_path, monkeypatch
):
    # the whole way outside the game: her real order file, Windows, and the real eye.lua with Lua's own io.open
    full_id, current_ai, players = (
        0x0191DE10,
        0x0191DE7C,
        0x0115BDF8,
    )  # source: ai/eye/eye.lua (the same addresses)
    entry = full_id + 2 * 4
    memory = {EYE_TICK: 318, EYE_VIEW: 14, entry: GONE, current_ai + 2 * 4: run.HER_COMPUTER}
    memory[players + 2 * 0x39F4 + 8960] = (
        run.SAMURAI
    )  # source: ai/eye/eye.lua PLAYER_SIZE and P.ai_type
    tick, folder = real_eye(tmp_path, monkeypatch, memory)
    held = run.hold_seats(str(folder), None)
    try:
        tick()
        assert memory[entry] == 1
    finally:
        run.release_seats(held, str(folder))
    memory[entry] = GONE  # the next load takes the entry away
    (folder / run.SEATS).write_text(run.seat_order(None), encoding="ascii")  # an order nobody holds
    tick()
    assert memory[entry] == GONE


# --- every unit and building of the map into the record, as often as Daniel sets ---

UNIT_TABLE = "tick %d\nnr besitzer typ x y leben\n1 2 22 337 190 20000\n2 1 24 260 255 15000\n"
BUILDING_TABLE = "nr besitzer typ x y leben uid\n1 1 41 336 186 0 3826\n"


def files(tick=9, units=UNIT_TABLE):
    """What the bridge's folder gives her: the trees, and the two tables of a look at everything."""
    texts = {"baeume.txt": TREES, "lagebild.txt": units % tick, "gebaeude.txt": BUILDING_TABLE}
    return texts.__getitem__


def looker(every, bridge=None, read=None, **more):
    """She holds place 2 of a fresh match and keeps a record, with `every` ticks between two looks at everything."""
    bridge, notes, said = bridge or Bridge(), Notes(), []
    p = run.Player(
        bridge, TABLE, read or files(), said.append, journal=notes, snapshot_ticks=every, **more
    )
    p.step(view(1, entry=GONE))
    p.step(view(2))
    return p, bridge, notes


def looks(bridge):
    return [c for c in bridge.sent if "lagebild" in c]


def test_without_a_number_of_ticks_she_never_asks_for_the_list_of_everything():
    # how often is Daniel's to decide (src/selfaware/limits.py, SNAPSHOT_TICKS); until then no list
    p, bridge, notes = looker(None)
    for tick in (3, 400, 9000):
        p.step(view(tick))
    assert looks(bridge) == [] and notes.of("snapshot") == []


def test_coming_into_a_match_she_writes_down_every_unit_and_building_with_english_columns():
    p, bridge, notes = looker(500)
    p.step(view(3))
    assert looks(bridge) == [{"lagebild": True, "fuer": 2, "von": list(HOME)}]
    (taken,) = notes.of("snapshot")
    assert (
        taken["tick"] == 9 and taken["all_knowing"] is True
    )  # the tick the bridge took the list at
    assert taken["units"] == {
        "columns": ["number", "owner", "type", "x", "y", "health"],
        "rows": [[1, 2, 22, 337, 190, 20000], [2, 1, 24, 260, 255, 15000]],
    }
    assert taken["buildings"]["columns"][-1] == "uid" and taken["buildings"]["rows"] == [
        [1, 1, 41, 336, 186, 0, 3826]
    ]


def test_the_next_list_follows_when_the_set_number_of_ticks_has_passed():
    p, bridge, notes = looker(500)
    for tick in (3, 4, 250, 502):
        p.step(view(tick))
    assert len(looks(bridge)) == 1
    p.step(view(503))
    p.step(view(504))
    assert len(looks(bridge)) == 2 and len(notes.of("snapshot")) == 2


def test_coming_back_into_a_match_she_takes_a_list_at_once():
    p, bridge, notes = looker(500)
    p.step(view(3))
    p.step(view(3, kept=1))  # the match was loaded at this very tick
    p.step(view(4, kept=1))
    assert len(looks(bridge)) == 2


def test_she_plays_before_she_looks_so_a_list_that_cannot_be_had_costs_no_move():
    bridge = Bridge(silent={"lagebild": 1})
    p, bridge, notes = looker(500, bridge)
    with pytest.raises(hands.NoAnswer):
        p.step(view(3))
    assert [b["mapper"] for b in bridge.builds()] == [
        51
    ]  # the hut of this view went out all the same


def test_a_list_that_could_not_be_had_is_not_asked_for_again_at_every_view():
    # the game works for every such list; asking at every view would slow it down
    bridge = Bridge(silent={"lagebild": 1})
    p, bridge, notes = looker(500, bridge)
    with pytest.raises(hands.NoAnswer):
        p.step(view(3))
    for tick in (4, 5, 6):
        p.step(view(tick))
    assert len(looks(bridge)) == 1
    p.step(view(504))
    assert len(looks(bridge)) == 2 and len(notes.of("snapshot")) == 1


def test_with_a_list_at_every_tick_a_bridge_that_never_answers_is_asked_ever_more_rarely():
    # Daniel's setting is a list at every tick. The checker's finding of 24.12.2026: then a list that could not be had
    # WAS asked for at every view - 10 requests in 10 views, each of which can hold her up for the channel's whole wait
    bridge = Bridge(silent={"lagebild": 1000})
    p, bridge, notes = looker(1, bridge)
    asked_at = []
    for tick in range(3, 40):
        before = len(looks(bridge))
        try:
            p.step(view(tick))
        except hands.NoAnswer:
            pass
        if len(looks(bridge)) > before:
            asked_at.append(tick)
    assert asked_at == [3, 6, 11, 20, 37]  # 2, 4, 8, 16 views let pass in between
    assert len(bridge.builds()) >= 1  # and she played all the same


def test_after_a_list_that_came_she_asks_at_every_tick_again_and_starts_her_count_of_failures_anew():
    bridge = Bridge(silent={"lagebild": 1})
    p, bridge, notes = looker(1, bridge)
    with pytest.raises(hands.NoAnswer):
        p.step(view(3))
    for tick in range(4, 12):
        p.step(view(tick))
    assert len(notes.of("snapshot")) == 6  # views 4 and 5 passed, then one at each of 6 to 11
    bridge.silent["lagebild"] = (
        1  # one more that cannot be had: she lets two views pass again, not four
    )
    with pytest.raises(hands.NoAnswer):
        p.step(view(12))
    for tick in (13, 14, 15):
        p.step(view(tick))
    assert len(notes.of("snapshot")) == 7


def test_a_column_of_the_bridge_without_an_english_name_is_an_error_and_nothing_is_written_down():
    # the plan's counter-check of 24.12.2026: it must not slip into the record under its German name
    unknown = "tick %d\nnr besitzer wegindex\n1 2 3\n"
    p, bridge, notes = looker(500, read=files(units=unknown))
    with pytest.raises(ValueError, match="wegindex"):
        p.step(view(3))
    assert notes.of("snapshot") == []


def test_a_table_she_cannot_read_is_not_asked_for_again_at_the_next_view_either():
    # with a list at every tick: the same table would come again, and the same error, at every view
    unknown = "tick %d\nnr besitzer wegindex\n1 2 3\n"
    p, bridge, notes = looker(1, read=files(units=unknown))
    with pytest.raises(ValueError, match="wegindex"):
        p.step(view(3))
    for tick in (4, 5):
        p.step(view(tick))
    assert len(looks(bridge)) == 1
    with pytest.raises(ValueError, match="wegindex"):
        p.step(view(6))
    assert len(looks(bridge)) == 2


def test_without_a_record_she_does_not_ask_the_game_for_the_list():
    bridge, said = Bridge(), []
    p = run.Player(bridge, TABLE, files(), said.append, snapshot_ticks=500)
    for tick, entry in ((1, GONE), (2, 1), (3, 1)):
        p.step(view(tick, entry=entry))
    assert looks(bridge) == []


def test_a_match_she_only_watches_gets_no_list():
    bridge, notes, said = Bridge(), Notes(), []
    p = run.Player(bridge, TABLE, files(), said.append, journal=notes, snapshot_ticks=500)
    for tick in (1, 2, 3):
        p.step(view(tick, entry=GONE, sits=RATS))
    assert bridge.sent == []


def test_a_real_record_takes_the_list_she_writes_down(tmp_path):
    # the real journal: the line has to pass the record's own list of names
    said = []
    journal = run.record.Journal(
        str(tmp_path), GAME, lambda: WHEN, lambda: "0123abcd4567", said.append
    )
    p = run.Player(Bridge(), TABLE, files(), said.append, journal=journal, snapshot_ticks=500)
    for tick, entry in ((1, GONE), (2, 1), (3, 1)):
        p.step(view(tick, entry=entry))
    p.closing()
    of_the_match, its_snapshots = sorted(tmp_path.iterdir())
    assert its_snapshots.name == of_the_match.name.replace(".jsonl.gz", ".snapshots-1.jsonl.gz")
    (taken,) = run.record.read(str(its_snapshots))
    assert len(taken["units"]["rows"]) == 2 and taken["all_knowing"] is True
    assert "snapshot" not in [line["kind"] for line in run.record.read(str(of_the_match))]


def test_daniels_number_for_the_list_stands_in_the_one_place_for_limits():
    # Daniel 24.12.2026: "jeden takt, später wenn man merkt dass es keinen mehrgewinn bietet auch weniger"
    from selfaware import limits

    assert isinstance(limits.SNAPSHOT_TICKS, int) and limits.SNAPSHOT_TICKS > 0


def test_how_often_she_takes_the_list_comes_from_the_one_place_for_limits(monkeypatch, tmp_path):
    from selfaware import limits

    monkeypatch.setattr(limits, "SNAPSHOT_TICKS", 1234, raising=False)
    assert starter_run(monkeypatch, tmp_path, A_MENU)["snapshot_ticks"] == 1234


def test_the_starter_hands_her_the_way_to_take_her_order_back(monkeypatch, tmp_path):
    happened = starter_run(
        monkeypatch, tmp_path, [(view(1, screen=41), 1), (view(1, screen=41), 2)]
    )
    held_then = [entry for entry in happened["seats"] if entry[0] == "released"]
    happened["release"]()
    assert (
        len([entry for entry in happened["seats"] if entry[0] == "released"]) == len(held_then) + 1
    )


def test_while_no_number_is_set_in_the_limits_the_starter_hands_her_none(monkeypatch, tmp_path):
    from selfaware import limits

    monkeypatch.delattr(limits, "SNAPSHOT_TICKS", raising=False)
    assert starter_run(monkeypatch, tmp_path, A_MENU)["snapshot_ticks"] is None
