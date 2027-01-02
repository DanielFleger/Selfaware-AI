"""SamurAI's player (ai/run.py, class Player): what she sends for a row of views, with a stand-in for the bridge.

The stand-in answers in the bridge's own line formats (logik.lua). No game, no clock: every test hands her views one by
one. Several cases come from the checker's findings of 23.12.2026."""

import ctypes
import datetime
import importlib.util
import json
import os
import re
import sys
import types
from pathlib import Path

import game_memory
import pytest

from selfaware.game.ucp import shared_file

EYE_TICK, EYE_VIEW = (
    0x0117CADC,
    0x01FE7D1C,
)  # source: ai/eye/eye.lua TICK and VIEW (the same addresses)
PATH = Path(__file__).resolve().parent.parent / "ai" / "run.py"
spec = importlib.util.spec_from_file_location("samurai_run", PATH)
run = importlib.util.module_from_spec(spec)
spec.loader.exec_module(run)
hands = run.hands
situation = run.situation

TABLE = {
    "BT_WOODCUTTERSHUT": {"mapper": 51, "b": 3, "laufzeit": 3, "name": "Holzfaellerhuette"},
    "BT_GRANARY": {"mapper": 80, "b": 4, "laufzeit": 19, "name": "Kornspeicher"},
    "BT_APPLEFARM": {"mapper": 72, "b": 10, "laufzeit": 32, "name": "Apfelplantage"},
    "BT_HOVEL": {"mapper": 54, "b": 4, "laufzeit": 1, "name": "Huette"},
    "BT_MERCENARYPOST": {"mapper": 86, "b": 5, "laufzeit": 8, "name": "Soeldnerposten"},
    "BT_MARKETPLACE": {"mapper": 77, "b": 5, "laufzeit": 26, "name": "Marktplatz"},
    "BT_WHEATFARM": {"mapper": 70, "b": 9, "laufzeit": 30, "name": "Getreidefarm"},
    "BT_MILL": {"mapper": 74, "b": 3, "laufzeit": 34, "name": "Muehle"},
    "BT_BAKERY": {"mapper": 75, "b": 4, "laufzeit": 17, "name": "Baeckerei"},
    "BT_HOPFARM": {"mapper": 71, "b": 9, "laufzeit": 31, "name": "Hopfenfarm"},
    "BT_BREWERY": {"mapper": 76, "b": 4, "laufzeit": 18, "name": "Brauerei"},
    "BT_QUARRY": {"mapper": 56, "b": 6, "laufzeit": 20, "name": "Steinbruch"},
    "BT_OXTETHER": {"mapper": 55, "b": 2, "laufzeit": 4, "name": "Ochsenkarren"},
    "BT_IRONMINE": {"mapper": 90, "b": 4, "laufzeit": 5, "name": "Eisenmine"},
    "BT_FLETCHER": {"mapper": 50, "b": 4, "laufzeit": 12, "name": "Bogenmacher"},
    "BT_POLETURNER": {"mapper": 82, "b": 4, "laufzeit": 14, "name": "Lanzenmacher"},
    "BT_ARMORY": {"mapper": 81, "b": 4, "laufzeit": 11, "name": "Waffenkammer"},
    "BT_STOCKPILE": {"mapper": 52, "b": 5, "laufzeit": 10, "name": "Lagerplatz"},
}  # as VillageStudio/lib/gebaeude.json has them
COSTS = {
    3: 3,
    19: 5,
    32: 5,
    1: 6,
    8: 10,
    26: 5,
    30: 15,
    34: 20,
    17: 10,
    31: 15,
    18: 10,
    20: 20,
    4: 5,
    5: 20,
    12: 20,
    14: 10,
    11: 5,
    10: 0,  # a stockpile block costs nothing (shc-lexicon buildings/stockpile.json, cost.game)
}  # source: the game's cost table, read through the bridge on 23.12.2026 ("kosten"); the post's 10 wood from the older
# notes (belege/2026-12-24_team-partie/altbestand_fuer_team-partie.md, section 2); post 10 and market 5 read from the
# game in team probe 9 of 24.12.2026 (the event costs_read of her record)
GOLD_COSTS = {
    12: 100,
    14: 100,
}  # source: shc-lexicon buildings/fletcher.json and poleturner.json, cost.game - the gold beside the wood
SALE_WORDS = [
    0,
    0,
    5,
    40,
    35,
    0,
    115,
    50,
    50,
    40,
    20,
    20,
    20,
    20,
    50,
    0,
    50,
    75,
    150,
    50,
    90,
    150,
    150,
    60,
    150,
]
# source: shc-lexicon goods.json, sell_game by ware number - what a lot of five pieces sells for in the base game
BUY_WORDS = [
    0,
    0,
    20,
    75,
    70,
    0,
    225,
    100,
    100,
    115,
    40,
    40,
    40,
    40,
    100,
    0,
    160,
    155,
    290,
    100,
    180,
    290,
    290,
]
BUY_WORDS += [
    125,
    290,
    0,
]  # source: shc-lexicon goods.json, buy_game by ware number - what a lot of five costs
NO_DEPOSITS = (
    "x0=0 y0=0 x1=0 y1=0\n.\n"  # the bridge's resource map of a map without stone and iron ore
)
KNOWN = {
    13: 40.0,
    2: 10.0,
    10: 5.0,
    14: 4.0,
    4: 3.0,
    6: 3.0,
    17: 2.0,
    19: 2.0,
}  # what the Player of most tests is told a worker brings in a month, by the ware of his chain: apples most, wood
# next - so a free peasant gets an apple farm, and a hut where the farm is held back. Not measured values
TREES = "nr art zustand x y stufe rest voll groesse\n1 2 2 300 200 3 9 9 3\n2 2 2 100 100 3 9 9 3\n"
FELLABLE = [(100, 100), (300, 200)]  # the trees of that list, the one nearer to HOME first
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
    "lords": [{"current_ai": 4, "version": "c4ec64e3"}],
}
WHEN = datetime.datetime(2026, 12, 24, 13, 59, 1, tzinfo=datetime.timezone.utc)
SEED = 1798114976  # source: the mark of the probe match started 24.12.2026 13:22:56 (SAI_2026-12-24_probe_partie-kennzeichen.txt)
OTHER_SEED = 1798050411  # source: the mark of the Rat match of 23.12.2026 19:26:51 (the same probe)
GONE = -1  # source: measured 24.12.2026 - the human entry of a computer place, and of any place after a load
HERS = (run.SAMURAI, run.HER_COMPUTER)  # (AI type, computer player) of the place that shows SamurAI
RATS = (2, 1)  # source: measured 24.12.2026 - the Rat's place read AI type 2 and computer player 1
HUMANS = (0, 0)  # source: measured 24.12.2026 - the human's place
NOBODY = (0, 0)  # with the entry gone: what her older three-write take-over read after a load
ENTRY_2 = 0x0191DE18  # the human entry of place 2 (hands.HUMAN_ENTRY + 2 * 4)
KIND_2 = hands.ai_type_address(
    2
)  # its AI type - 0x011654E0, as the bridge named it in team probe 3 of 24.12.2026
TAKE_2 = [ENTRY_2, KIND_2]  # her two writes for place 2, in their order

ARCHERS_HOME = 8  # source: own choice SAI 24.12.2026 - her archers at her keep in these castles


@pytest.fixture
def archers_due(monkeypatch):
    """A need for ARCHERS_HOME archers after all her others: what the tests of an order to recruit are given to recruit."""
    needs = run.army.needs

    def told(s):
        lacks = ARCHERS_HOME - s["units"].get(ARCHER, 0)
        need = {"purpose": "defence", "unit_type": ARCHER, "size": ARCHERS_HOME, "missing": lacks}
        return needs(s) + ([dict(need, against=1)] if lacks > 0 else [])

    monkeypatch.setattr(run.army, "needs", told)


class Bridge:
    """Stands in for the bridge: remembers every command and answers in the bridge's line formats.

    free: how many free places lie in a row east of a search's centre (a number, or {mapper: number}). silent: {command word: how many times it gets no
    answer}. keep: the keep type both players have. refuse / unstamped: what happens to builds.
    no_way: tiles the game does not take as a destination. unstamped_orders: the words of commands beyond building
    that go in without her stamp. late_warning: the words of commands whose answer carries the bridge's warning about an
    EARLIER command that went in without her stamp. not_taken: {command word: how many times the game does not take it}."""

    def __init__(
        self,
        free=40,
        silent=None,
        keep=41,
        refuse=0,
        unstamped=False,
        keeps=None,
        no_way=(),
        unstamped_orders=(),
        late_warning=(),
        not_taken=None,
    ):
        self.late_warning, self.not_taken = tuple(late_warning), dict(not_taken or {})
        self.queue = 1  # the place the bridge names for an order for units in its queue
        self.sent, self.free, self.keep = [], free, keep
        self.keeps = keeps or {2: HOME, 1: OTHER}  # where each place's keep stands
        self.silent = dict(silent or {})
        self.refuse, self.unstamped = refuse, unstamped
        self.no_way, self.unstamped_orders = set(no_way), tuple(unstamped_orders)
        self.prices = list(SALE_WORDS)  # what a lot of each ware sells for, by its number
        self.world = (
            None  # the files of the bridge this stand-in writes to, when a test has both (seated)
        )
        self.drags_fail = 0  # so many wall drags the game takes and then drops whole

    def __call__(self, commands):
        """Every command of a list is answered, as the bridge does it."""
        self.sent += commands
        return [line for c in commands for line in self.answer(c)]

    def answer(self, c):
        """reply(), with the warning in front for the words of `late_warning`: the bridge stamps an order for units
        when it works its queue off, and its warning then stands in whatever answer comes next."""
        word = [w for w in hands.COMMANDS if w in c][0]
        late = [
            "[villagestudio]: ABSENDER: Eintrag 5 passt nicht (Art 28, Zustand 0) - Befehl 28 nicht gestempelt"
        ]
        return (late if word in self.late_warning else []) + self.reply(c)

    def reply(self, c):
        word = [w for w in hands.COMMANDS if w in c][0]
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
            keeps = self.keeps if c[word]["typ"] == self.keep else {}
            keeps = {s: xy for s, xy in keeps.items() if c[word].get("spieler") in (None, s)}
            lines = [
                "[villagestudio]: GEBAEUDE %d: Typ %d, Spieler %d, Ort (%d,%d), Eingang (0,0)"
                % ((s + 5, self.keep, s) + xy)
                for s, xy in keeps.items()
            ]
            return lines + ["[villagestudio]: GEBAEUDE: %d gefunden." % len(keeps)]
        if word == "kosten":
            typ = c[word]["typ"]
            gold = GOLD_COSTS.get(typ, 0)
            return [
                "[villagestudio]: KOSTEN Typ %d: Holz %d->%d, Stein 0->0, Eisen 0->0, Pech 0->0, Gold %d->%d"
                % (typ, COSTS[typ], COSTS[typ], gold, gold)
            ]
        if word == "peek":
            table = BUY_WORDS if c[word] == hands.BUY_PRICES else self.prices
            words = " ".join("%08X" % price for price in table)
            return ["[villagestudio]: PEEK 0x%08X: %s" % (c[word], words)]
        if word == "wegkarte":
            if self.world is not None:
                square = c[word]
                self.world.asked_ways = ((square["x0"], square["y0"]), (square["x1"], square["y1"]))
            return [
                "[villagestudio]: WEGKARTE Tick 9 (0,0)-(0,0): 1 Felder, 1 mit Weg -> abzug/wegkarte.txt"
            ]
        if word == "platzkarte":
            return ["[villagestudio]: QUITTUNG 1"]  # no map of the free ground: her stockpile stays
        if word == "rohstoffkarte":
            return [
                "[villagestudio]: ROHSTOFFKARTE (0,0)-(0,0): .=1; Baeume 2 von maxTreeCount 3 -> abzug/rohstoffe.txt, baeume.txt"
            ]
        if word in self.unstamped_orders:
            return [
                "[villagestudio]: ABSENDER: Eintrag 5 passt nicht (Art 31, Zustand 0) - Befehl 31 nicht gestempelt",
                "[villagestudio]: WERBE SPIELBEFEHL ANGRIFF eingereiht - abgesetzt=true",
            ]
        if word == "werbe":
            return [
                "[villagestudio]: WERBE Tick 9: Typ %d in Gebaeude 0 - abgesetzt=true"
                % c[word]["typ"]
            ]
        if word == "spielbefehl":
            values = c[word]["werte"]
            if c[word]["nr"] == hands.WALL_ORDER and self.world is not None:
                if self.drags_fail > 0:
                    self.drags_fail -= 1
                else:
                    self.world.walls |= {
                        (x, y)
                        for x in range(values[0], values[2] + 1)
                        for y in range(values[1], values[3] + 1)
                    }
            taken = "true"
            if self.not_taken.get(word, 0) > 0:
                self.not_taken[word] -= 1
                taken = "false"
            return [
                "[villagestudio]: SPIELBEFEHL Tick 1: Nr %d Werte [%d] - abgesetzt=%s"
                % (c[word]["nr"], c[word]["werte"][0], taken)
            ]
        if word == "abreissen":
            return [
                "[villagestudio]: ABREISSEN Tick 9: Nr %d (Typ 3, uid 9) - abgesetzt=true"
                % c[word]["nr"]
            ]
        if word == "laufDirekt":
            return ["[villagestudio]: LAUFDIREKT: true"]
        if word == "halten":
            if "los" in c[word]:
                return ["[villagestudio]: HALTEN: %d losgelassen (Tick 9)." % len(c[word]["los"])]
            return [
                "[villagestudio]: HALTEN Tick 9: %d Einheiten festgehalten bei (%d,%d), Befehl angenommen 1."
                % (len(c[word]["nr"]), c[word]["x"], c[word]["y"])
            ]
        if word == "wegtest":
            bits = "".join("0" if tuple(p) in self.no_way else "1" for p in c[word]["punkte"])
            return [
                "[villagestudio]: WEGTEST %d: %s (Typ 37, altes Laufziel (1,1) zurueck)"
                % (c[word]["nr"], bits)
            ]
        if word == "angriff":
            return [
                "[villagestudio]: ANGRIFF eingereiht Tick 9: %d Einheiten, Schlange %d"
                % (len(c[word]["einheiten"]), self.queue)
            ]
        if word == "platzsuche":
            p = c[word]
            n = self.free.get(p["mapper"], 40) if isinstance(self.free, dict) else self.free
            free = [(p["x"] + i, p["y"]) for i in range(1, n + 1) if i <= p["r"]][: p["max"]]
            if p["r"] == 0 and n:
                free = [
                    (p["x"], p["y"])
                ]  # the place itself: a building of her blocks (Player.block_place)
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
            "[villagestudio]: BAUE Tick 1: Mapper %d bei (%d,%d), Groesse %d, Drehung 0 - abgesetzt=%s"
            % (b["mapper"], b["x"], b["y"], b["groesse"], taken)
        ]

    def builds(self):
        return [c["baue"] for c in self.sent if "baue" in c]

    def searches(self):
        return [c["platzsuche"] for c in self.sent if "platzsuche" in c]

    def pokes(self):
        return [c["poke"] for c in self.sent if "poke" in c]

    def writes(self):
        """What she wrote into the game: (address, value)."""
        return [(c["poke"], c["wert"]) for c in self.sent if "poke" in c]

    def recruits(self):
        return [c["werbe"]["typ"] for c in self.sent if "werbe" in c]

    def levels(self):
        """(game command, level) of every tax and ration command."""
        return [
            (c["spielbefehl"]["nr"], c["spielbefehl"]["werte"][0])
            for c in self.sent
            if "spielbefehl" in c
        ]

    def buys(self):
        """The ware of every lot she bought at the market."""
        trades = [c["spielbefehl"] for c in self.sent if "spielbefehl" in c]
        return [
            t["werte"][1] for t in trades if t["nr"] == hands.TRADE and t["werte"][0] == hands.BUY
        ]

    def sales(self):
        """The ware of every lot she sold at the market."""
        trades = [c["spielbefehl"] for c in self.sent if "spielbefehl" in c]
        return [
            t["werte"][1] for t in trades if t["nr"] == hands.TRADE and t["werte"][0] == hands.SELL
        ]

    def walks(self):
        """(units, tile) of every move she sent."""
        orders = [c["angriff"] for c in self.sent if "angriff" in c]
        return [(o["einheiten"], tuple(o["lauf"])) for o in orders if "lauf" in o]

    def attacks(self):
        """(units, target unit) of every attack she sent."""
        orders = [c["angriff"] for c in self.sent if "angriff" in c]
        return [(o["einheiten"], o["ziel"]) for o in orders if "ziel" in o]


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
    kind=None,
    gold=0,
    tax=3,
    rations=2,
    popularity=60,
    teams=(1, 2),
    spare=0,
    food=0,
    wares=None,
    ale=0,
):
    """A view of the eye with two castles: a human on place 1, and on place 2 whoever `sits` there, as (AI type,
    computer player), with its human entry: 1 (the default) is a computer place that is hers - its AI type reads 0
    then - and GONE one whose built-in computer player plays. `kind` puts another AI type there (17 with the entry at
    1: the entry alone). `seed` is the mark of the match, `kept` how often the eye has put a seat back.
    Her castle by default as her rules leave it alone: no tax (level 3), normal rations, and nothing she gains in
    popularity elsewhere (`spare`, in points a week - her tax rule takes what that pays for; the stand-in puts it into
    the part for her food, as the game does with what double rations give). `ale`: what her working inns give, in
    points a week. `teams` are the team numbers of place 1 and place 2."""
    units = {"2:1": peasants, "1:1": 4}
    units.update(workers or {})
    built = {"2:%d" % keep: her_keeps, "1:%d" % keep: 1}
    built.update(buildings or {})
    castle = {
        "tax_level": 3,
        "rations": 2,
        "popularity": 6000,
        "pop_tax": 0,
        "pop_food": 0,
        "pop_crowding": 0,
        "pop_fear": 0,
        "pop_ale": 0,
        "pop_religion": 0,
        "pop_fair": 0,
    }
    you = dict(
        castle,
        slot=1,
        ai_type=0,
        current_ai=0,
        human_entry=1,
        goods=[0, 50] + [0] * 22,
        population=4,
        housing=10,
        team=teams[0],
    )
    hers = (
        entry == 1 and sits[1] != 0
    )  # a computer place with the entry at 1: by her two writes its AI type reads 0
    goods = [0, wood] + [0] * 22
    goods[14] = gold  # source: ai/brain/situation.py GOLD
    goods[12] = food  # source: ai/brain/situation.py FOOD - fruit, the last of the four kinds
    for ware, pieces in (
        wares or {}
    ).items():  # any other ware of hers, by the number the market knows it by
        goods[ware - 1] = pieces
    her = dict(
        castle,
        slot=2,
        ai_type=(0 if hers else sits[0]) if kind is None else kind,
        current_ai=sits[1],
        human_entry=entry,
        goods=goods,
        population=population,
        housing=housing,
        team=teams[1],
        tax_level=tax,
        rations=rations,
        popularity=popularity * 100,
        pop_food=spare * 100,
        pop_ale=ale * 100,
    )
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


# what stands in a castle whose market and four hovels are up, beside its granary: her next buildings are huts
TOWN = {"2:19": 1, "2:26": 1, "2:1": 4}
# her opening, whole: ten huts and seven apple farms with their people, and the post
AFTER_OPENING = dict(TOWN, **{"2:3": 10, "2:32": 7, "2:8": 1})
STAFF = {"2:3": 10, "2:13": 7}  # ten woodcutters, seven apple farmers


def town(tick, **more):
    """A view with wood for exactly one building, a woodcutter's hut."""
    more["buildings"] = dict(TOWN, **(more.get("buildings") or {}))
    return view(tick, **dict({"wood": 4}, **more))


def settled(buildings=None, workers=None, **more):
    """What scene() needs for a castle whose opening stands and whose workplaces have their people: what she builds
    now is a hovel or what her reckoning names for the peasants at her fire."""
    castle = {"population": 30, "housing": 42}
    castle["buildings"] = dict(AFTER_OPENING, **(buildings or {}))
    castle["workers"] = dict(STAFF, **(workers or {}))
    return dict(castle, **more)


# more people than her opening makes room for: whatever stands in such a castle, her opening is behind her as soon as
# it has a granary, a market and a post
LATER = {"population": 50, "housing": 60}


def player(bridge, **more):
    said = []
    more.setdefault("known", KNOWN)
    p = run.Player(bridge, TABLE, lambda name: TREES, said.append, **more)
    return p, said


def taken_over(bridge, **more):
    """She has come into a fresh match and holds place 2: the game showed her there, she wrote its entry, the eye
    confirmed it."""
    p, said = player(bridge, **more)
    p.step(view(1, entry=GONE))
    p.step(view(2))
    return p, said


def test_she_takes_the_place_that_shows_samurai_by_her_two_writes_and_repeats_them_until_the_eye_confirms():
    bridge = Bridge()
    p, said = player(bridge)
    p.step(view(1, entry=GONE))
    assert bridge.writes() == [(ENTRY_2, 1), (KIND_2, 0)]  # the entry, then the AI type
    assert not p.sat
    p.step(view(2, entry=GONE))
    assert bridge.pokes() == TAKE_2 * 2
    assert not p.sat and not bridge.builds()
    p.step(view(3))
    assert p.sat and p.slot == 2
    assert len([line for line in said if "übernimmt" in line]) == 1
    assert "Platz 2 übernommen (im Spiel bestätigt)." in said


def test_a_place_that_reads_as_hers_already_needs_no_write_of_her_own():
    # a match she comes back into: both of her writes stand
    bridge = Bridge()
    p, said = player(bridge)
    p.step(view(1, kept=1))
    assert bridge.pokes() == [] and p.sat
    assert "Platz 2 übernommen (im Spiel bestätigt)." in said


def test_a_place_with_the_entry_alone_gets_both_writes_before_she_plays_it():
    # with her starter running, the eye puts the entry in at the first tick of the match (ai/eye/eye.lua, keep_seats).
    # The entry alone is not enough: the game still set that place's tax and called its units back (measured
    # 24.12.2026, team probe 3, steps 3 and 4b)
    bridge = Bridge()
    p, said = player(bridge)
    p.step(view(1, kept=1, kind=run.SAMURAI))
    assert bridge.writes() == [(ENTRY_2, 1), (KIND_2, 0)] and not p.sat
    p.step(view(2, kept=1))
    assert p.sat and bridge.pokes() == TAKE_2
    assert "Platz 2 übernommen (im Spiel bestätigt)." in said


def test_a_place_she_held_that_nobody_plays_after_a_load_is_taken_again():
    # a save of a place that was hers, loaded while nothing kept the seat: entry gone, AI type still 0 (team probe 3,
    # step 7). She had not been in the match with this program: she takes the place she finds
    bridge = Bridge()
    p, said = player(bridge)
    p.step(view(7000, entry=GONE, kind=0))
    assert bridge.writes() == [(ENTRY_2, 1), (KIND_2, 0)] and not p.sat
    p.step(view(7001))
    assert p.sat


def test_a_take_over_that_got_no_answer_is_tried_again_at_the_next_view():
    bridge = Bridge(silent={"poke": 1})
    p, said = player(bridge)
    with pytest.raises(hands.NoAnswer):
        p.step(view(1, entry=GONE))
    assert not p.sat
    p.step(view(2, entry=GONE))
    assert bridge.pokes() == TAKE_2 * 2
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


def test_a_player_that_looks_for_its_place_on_its_own_takes_the_first_that_shows_samurai():
    # her starter makes one Player for each such place and names it its place (Seats; the tests of the team match
    # further down): this one stands alone, and must not say that she plays one place only
    bridge = Bridge()
    p, said = player(bridge)
    both = view(1, entry=GONE)
    both["players"][0].update(ai_type=HERS[0], current_ai=HERS[1], human_entry=GONE)
    p.step(both)
    p.step(both)
    assert set(bridge.pokes()) == {hands.HUMAN_ENTRY + 4, hands.ai_type_address(1)}
    assert not [line for line in said if "SamurAIs" in line]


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
    assert bridge.pokes() == TAKE_2 and not bridge.builds()
    p.step(view(701, sits=sits))
    assert p.sat and p.how == "told"
    p.step(view(702, sits=sits, wood=5))
    assert [b["mapper"] for b in bridge.builds()] == [80]


def test_a_humans_place_daniel_named_is_played_without_any_write():
    bridge = Bridge()
    p, said = player(bridge, slot=2)
    p.step(view(700, sits=HUMANS, wood=5))
    p.step(view(701, sits=HUMANS, wood=5))
    assert bridge.pokes() == []
    assert (
        "SamurAI spielt Platz 2. Dort sitzt kein Computerspieler; es war nichts umzustellen."
        in said
    )
    assert [b["mapper"] for b in bridge.builds()] == [80]


def test_the_place_daniel_named_wins_over_the_one_that_shows_samurai():
    bridge = Bridge()
    p, said = player(bridge, slot=1)
    p.step(view(1, entry=GONE))
    assert p.slot == 1 and p.how == "told" and bridge.pokes() == []


@pytest.mark.parametrize("entry, sits", [(GONE, NOBODY), (1, (5, 16)), (GONE, (17, 17)), (7, RATS)])
def test_a_place_that_reads_as_neither_a_humans_nor_a_computer_players_is_left_alone(entry, sits):
    # a save of her older three-write take-over reads so after a load; and where the eye's addresses do not fit a game,
    # the three fields do not agree. Nothing is written there.
    bridge = Bridge()
    p, said = player(bridge, slot=2)
    for tick in (9000, 9001):
        p.step(view(tick, entry=entry, sits=sits, kind=sits[0]))
    assert bridge.sent == []
    refusing = [line for line in said if "weder der Platz eines Menschen noch" in line]
    assert refusing == [
        "Platz 2 ist für das Spiel weder der Platz eines Menschen noch der eines Computerspielers. Ich schreibe nichts "
        "und schaue nur zu."
    ]


def test_her_first_go_takes_all_her_wood_pays_for_and_nothing_follows_until_the_eye_shows_it():
    # until 25.12.2026 one building a view, and none before the eye had shown the last one
    bridge = Bridge()
    p, said = taken_over(bridge)
    p.step(view(3))
    # 46 of her 50 wood: four huts share the 18 logs of the stand-in's two trees
    ordered = [80, 77, 54, 54, 54, 54, 51, 51, 51, 51]
    assert [b["mapper"] for b in bridge.builds()] == ordered
    # all of them in one list of commands: no question lies between them
    assert [c for c in bridge.sent if "baue" in c] == bridge.sent[-len(ordered) :]
    # the granary is looked for next to where an apple farm can stand - here one tile east of her keep
    assert (bridge.builds()[0]["x"], bridge.builds()[0]["y"]) == (HOME[0] + 2, HOME[1])
    # the first to the nearest tree - of the places the stand-in offers there the one that opens nearest to it -, the next
    # two to the other tree, where the first leaves them more, and the last to what is left at the near one
    huts = [(b["x"], b["y"]) for b in bridge.builds() if b["mapper"] == 51]
    assert huts == [(102, 97), (300, 197), (303, 197), (105, 97)]
    p.step(view(4))
    p.step(view(5))
    assert len(bridge.builds()) == len(
        ordered
    )  # their wood still lies in her store: it is spoken for
    p.step(view(6, wood=4, buildings=dict(TOWN, **{"2:3": 4})))
    assert p.orders == []
    assert any(
        line.startswith(
            "Takt 6: Kornspeicher, Marktplatz, 4 x Huette, 4 x Holzfaellerhuette stehen"
        )
        for line in said
    )
    # each building has a line of its own with its purpose
    assert len([line for line in said if ": baut " in line and "Zweck" in line]) == len(ordered)


def shown(world, bridge):
    """Every building she has ordered so far stands at its place, in the eye's list."""
    kinds = {building["mapper"]: building["laufzeit"] for building in TABLE.values()}
    listed = {b[2:5] for b in world.buildings}
    for i, b in enumerate(bridge.builds()):
        site = (kinds[b["mapper"]], b["x"], b["y"])
        if site not in listed:
            world.buildings.append((900 + i, 2) + site + (0, 0))


def test_every_free_peasant_gets_a_workplace_in_one_go_and_nobody_a_second_one():
    p, said, notes, bridge, world, locked = seated()
    p.step(scene(3, world, wood=50, peasants=4, **settled()))
    assert kinds_built(bridge) == ["BT_APPLEFARM"] * 4
    # the farms wait for their farmers: the four peasants are theirs
    shown(world, bridge)
    p.step(scene(4, world, wood=50, peasants=4, **settled({"2:32": 11})))
    assert len(bridge.builds()) == 4 and p.orders == []
    p.step(scene(5, world, wood=50, peasants=1, **settled({"2:32": 11}, {"2:13": 11})))
    assert kinds_built(bridge) == ["BT_APPLEFARM"] * 5


def test_without_wood_she_builds_nothing_and_asks_the_game_for_no_place():
    bridge = Bridge()
    p, said = taken_over(bridge)
    p.step(view(3, wood=2))
    assert bridge.builds() == [] and bridge.searches() == []


def on_the_rest_of_her_land(p, free, taken=()):
    """The bridge says that no farm has room in the circle she searches; on her whole land these places are free. Of those the game does
    not take the `taken` any more. Returns how often she asked for all of it, by how far that went."""
    asked, near = [], p.hands.place

    def place(building, around, skip=(), reach=400, fits=None, known=None):
        if building["mapper"] != TABLE["BT_APPLEFARM"]["mapper"]:
            return near(building, around, skip, reach, fits, known)
        return tuple(around) if reach == 0 and tuple(around) not in taken else None

    def free_ground(_read, building, side, around, reach):
        asked.append(reach)
        rows = [["-"] * 400 for _ in range(400)]
        for x, y in free:
            rows[y][x] = "+"
        return (0, 0), ["".join(row) for row in rows]

    p.hands.place, p.hands.free_ground = place, free_ground
    return asked


def farms_at(bridge):
    return [
        (b["x"], b["y"]) for b in bridge.builds() if b["mapper"] == TABLE["BT_APPLEFARM"]["mapper"]
    ]


def test_when_her_circle_is_full_she_plants_on_the_rest_of_her_own_land():
    p, said, notes, bridge, world, locked = seated()
    x, y = HOME
    p.castles, p.reach = (
        {2: HOME, 1: (x + 30, y)},
        30,
    )  # so near an ally's keep stands: her own land lies behind hers
    places = [(x - 34 - 12 * n, y) for n in range(3)]
    free = [*places, (places[0][0], y + 2), (x + 34, y)]
    asked = on_the_rest_of_her_land(p, free, taken=places[1:2])
    more = settled({"2:32": 11}, {"2:13": 11})
    p.step(scene(5, world, wood=50, peasants=3, **more))
    # the nearest first, none over another one, not where the game takes none any more, and none on the other's land
    assert farms_at(bridge) == [places[0], places[2]]
    assert len(asked) == 1 and asked[0] > p.reach
    # that is all of it: she asks for it again a year later
    assert p.far_field(4 + run.ASKED_AGAIN, HOME, None) is None and len(asked) == 1
    assert p.far_field(5 + run.ASKED_AGAIN, HOME, None) == places[0] and len(asked) == 2


def test_her_own_land_ends_where_another_keep_is_nearer():
    assert hands.own_land((200, 200), []) == max(
        hands.distance((200, 200), (x, y))
        for x in range(0, 400, 5)
        for y in range(0, 400, 5)
        if hands.on_the_map(x, y)
    )
    around = [(200 + 60 * dx, 200 + 60 * dy) for dx in (-1, 0, 1) for dy in (-1, 0, 1) if dx or dy]
    assert 25 <= hands.own_land((200, 200), around) < 30


def test_she_looks_no_farther_than_the_nearest_other_castle_is_away():
    bridge = Bridge(free=0)
    p, said = taken_over(bridge)
    for tick in (3, 4, 5):
        p.step(view(tick))
    far = hands.distance(HOME, OTHER)
    assert p.reach == far
    # a hut stands at its tree or not at all, and a woodcutter without a tree in his reach is no use
    huts = [s for s in bridge.searches() if s["mapper"] == 51]
    assert [(s["x"], s["y"]) for s in huts] == [at_its_door((100, 100)), at_its_door((300, 200))]
    assert [s["r"] for s in huts] == [run.layout.AT_A_TREE] * 2
    radii = [s["r"] for s in bridge.searches() if s["mapper"] == 77]
    assert set(radii) == {far}
    assert bridge.builds() == []


def test_a_building_without_a_place_is_passed_over_and_she_goes_on_with_the_next():
    # probe 3 on 23.12.2026: no place left for an apple farm - she stood still with wood, free peasants and full houses
    p, said, notes, bridge, world, locked = seated(bridge=Bridge(free={72: 0}))
    p.step(scene(3, world, wood=5, peasants=1, **settled({"2:32": 0}, {"2:13": 0})))
    assert "BT_APPLEFARM" in p.no_place
    # her store is empty, but a wheat farm alone feeds nobody (team probe 19, 25.12.2026): with no place for apples
    # she goes on with what her reckoning names next - by what this Player is told, a woodcutter's hut
    assert kinds_built(bridge) == ["BT_WOODCUTTERSHUT"]
    shown(world, bridge)
    full = settled({"2:32": 0, "2:3": 11}, {"2:3": 11, "2:13": 0}, population=42)
    p.step(scene(4, world, wood=6, **full))
    assert kinds_built(bridge) == ["BT_WOODCUTTERSHUT", "BT_HOVEL"]
    assert len([line for line in said if "keinen freien Platz" in line]) == 1


def test_no_free_place_is_said_once_per_building_and_not_searched_again_every_view():
    bridge = Bridge(free=0)
    p, said = taken_over(bridge)
    for tick in range(3, 8):
        p.step(view(tick, population=10))
    blocked = set(p.no_place)
    asked = {"BT_GRANARY", "BT_MARKETPLACE", "BT_HOVEL", "BT_APPLEFARM", "BT_MERCENARYPOST"}
    assert asked <= blocked
    searched = len(bridge.searches())
    for tick in (20, 21, 22):
        p.step(view(tick, population=10))
    assert len(bridge.searches()) == searched and bridge.builds() == [] and p.no_place == blocked
    assert len([line for line in said if "keinen freien Platz" in line]) == len(blocked)


def test_after_a_few_searches_without_a_place_she_looks_on_at_the_next_view():
    bridge = Bridge(free=0)
    p, said = taken_over(bridge)
    p.step(view(3))
    missed = [s for s in bridge.searches() if s["r"] in (p.reach, run.layout.AT_A_TREE)]
    # the granary asks for the ground of the farms first: that is no search of its own
    assert len({(s["mapper"], s["x"], s["y"]) for s in missed} - {(72,) + HOME}) == run.SEARCHES


def test_a_near_search_without_an_answer_is_asked_again_and_not_taken_as_no_place():
    # silent about the farms' ground - then the granary goes to her keep - and about the granary's place
    bridge = Bridge(silent={"platzsuche": 2})
    p, said = taken_over(bridge)
    with pytest.raises(hands.NoAnswer):
        p.step(view(3, wood=5))
    assert p.no_place == set() and bridge.builds() == [] and p.orders == []
    p.step(view(4, wood=5))
    assert [b["mapper"] for b in bridge.builds()] == [80]


def test_when_the_game_falls_silent_in_the_middle_of_a_go_nothing_of_it_is_sent_or_noted():
    bridge = Bridge()
    p, said = taken_over(bridge)
    asked = []

    def silent_at_the_fourth(commands):
        asked.extend(c for c in commands if "platzsuche" in c)
        return ["[villagestudio]: QUITTUNG 1"] if len(asked) == 4 else bridge(commands)

    p.hands.send = silent_at_the_fourth
    with pytest.raises(hands.NoAnswer):
        p.step(view(3))
    assert bridge.builds() == [] and p.orders == []
    p.step(view(4))
    assert len(bridge.builds()) == 10


def test_a_building_whose_search_stays_without_an_answer_twice_in_a_row_waits_for_the_next_month():
    bridge = Bridge()
    p, said = taken_over(bridge)
    asked = []

    def silent_about_the_market(commands):
        market = [c for c in commands if c.get("platzsuche", {}).get("mapper") == 77]
        asked.extend(market)
        return ["[villagestudio]: QUITTUNG 1"] if market else bridge(commands)

    p.hands.send = silent_about_the_market
    with pytest.raises(hands.NoAnswer):
        p.step(view(3))
    assert "BT_MARKETPLACE" not in p.no_place and bridge.builds() == []
    p.step(view(4))
    assert "BT_MARKETPLACE" in p.no_place and len(asked) == 2
    # what comes behind it does not wait
    assert bridge.builds() and 77 not in [b["mapper"] for b in bridge.builds()]
    assert len([line for line in said if "blieb zweimal ohne Antwort" in line]) == 1
    p.step(view(5))
    assert len(asked) == 2
    month = run.economy.MONTH_TICKS
    p.hands.send = bridge
    p.step(view(month + 1))
    assert "BT_MARKETPLACE" not in p.no_place


def test_a_search_that_was_answered_in_between_does_not_count_as_unanswered_twice_in_a_row():
    bridge = Bridge()
    p, said = taken_over(bridge)
    # her first hut stays without an answer; asked again she gets one, and none for the hut after it
    hut, silent = TABLE[run.growth.HUT]["mapper"], [True, False, True]

    def about_the_huts(commands):
        huts = [c for c in commands if c.get("platzsuche", {}).get("mapper") == hut]
        mute = huts and silent and silent.pop(0)
        return ["[villagestudio]: QUITTUNG 1"] if mute else bridge(commands)

    p.hands.send = about_the_huts
    for tick in (3, 4):
        with pytest.raises(hands.NoAnswer):
            p.step(view(tick))
    p.step(view(5))
    assert not silent and [b["mapper"] for b in bridge.builds()].count(hut) == 4
    assert not [line for line in said if "ohne Antwort" in line]


def test_a_search_that_was_answered_in_between_begins_the_count_anew():
    bridge = Bridge()
    p, said = taken_over(bridge)
    silent = [True]

    def at_times_silent(commands):
        market = any(c.get("platzsuche", {}).get("mapper") == 77 for c in commands)
        return ["[villagestudio]: QUITTUNG 1"] if market and silent[0] else bridge(commands)

    p.hands.send = at_times_silent
    for tick, is_silent in ((3, True), (4, False), (5, True)):
        silent[0] = is_silent
        try:
            p.step(view(tick))
        except hands.NoAnswer:
            assert is_silent
    assert "BT_MARKETPLACE" not in p.no_place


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
        p.step(view(3, keep=keep, wood=5))
        assert p.home == HOME and len(bridge.builds()) == 1


def test_a_build_without_her_stamp_stops_her_for_the_match():
    bridge = Bridge(unstamped=True)
    p, said = taken_over(bridge)
    p.step(view(3, wood=5))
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
    p.step(town(3))
    assert p.orders == []
    p.step(town(4))
    assert [(b["x"], b["y"]) for b in bridge.builds()] == [(102, 97), (103, 97)]


def test_a_refused_build_leaves_the_others_of_its_go_standing():
    bridge = Bridge(refuse=1)
    p, said = taken_over(bridge)
    p.step(town(3, wood=9))  # three huts
    assert [o["place"] for o in p.orders] == [(300, 197), (303, 197)]
    assert (102, 97) in p.bad and p.wood_built == 6


def test_a_build_without_an_answer_stays_noted_so_that_no_second_order_goes_out():
    limit = 5
    bridge = Bridge(silent={"baue": 1})
    p, said = taken_over(bridge, order_ticks=limit)
    with pytest.raises(hands.NoAnswer):
        p.step(town(3))
    assert [o["place"] for o in p.orders] == [(102, 97)]
    p.step(town(4))
    p.step(town(3 + limit))
    assert len(bridge.builds()) == 1
    p.step(town(4 + limit))
    assert [(b["x"], b["y"]) for b in bridge.builds()] == [(102, 97), (103, 97)]


def test_an_open_order_stays_open_without_a_limit():
    bridge = Bridge()
    p, said = taken_over(bridge)
    p.step(town(3))
    for tick in range(4, 300):
        p.step(town(tick))
    assert len(bridge.builds()) == 1


def test_with_the_limit_many_failed_places_do_not_lock_the_building_out():
    # checker, 23.12.2026: the bridge hands back only as many places as asked for; with the nearest ones failed she must
    # still reach the ones behind them - as far as the tree's surroundings go, then at the next tree
    limit = 2
    bridge = Bridge()
    p, said = taken_over(bridge, order_ticks=limit)
    tick = 3
    # the stand-in's places lie in a row east of the search's centre; two of the near tree's lie off the map
    near, far = (
        [at_its_door(tree)[0] + 1 + i for i in range(run.layout.AT_A_TREE)] for tree in FELLABLE
    )
    places = [x for x in near if hands.on_the_map(x, at_its_door(FELLABLE[0])[1])] + far
    for _ in places:
        p.step(town(tick))
        tick += limit + 1
    assert [b["x"] for b in bridge.builds()] == places
    assert p.no_place == set()


def test_a_new_match_starts_from_nothing():
    bridge = Bridge()
    p, said = taken_over(bridge)
    p.step(view(3, wood=5))
    assert len(p.orders) == 1
    p.step(view(1, entry=GONE, sits=RATS, seed=OTHER_SEED))  # a match without her
    assert p.slot is None and p.orders == [] and p.home is None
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
    assert p.trees is None and p.orders == [] and not p.cost


def test_a_seat_the_eye_put_back_while_she_sat_is_a_load_and_she_comes_into_the_match_anew():
    # the same tick, map, mark and screen as before: a save loaded at the very tick it was made. Only a load takes the
    # entry away, so the eye's count is the sign.
    bridge = Bridge()
    p, said = taken_over(bridge)
    p.step(view(3))
    assert p.orders
    p.step(view(3, kept=1))
    assert len([line for line in said if line.startswith("Gefecht auf der Karte")]) == 2
    assert p.orders == [] and p.sat


def test_a_seat_that_is_gone_while_she_sat_is_a_load_too_and_she_writes_it_again():
    # the eye did not put it back (no order held, or a place the record gave her): she does it herself
    bridge = Bridge()
    p, said = taken_over(bridge)
    p.step(view(3))
    pokes = len(bridge.pokes())
    p.step(view(3, entry=GONE))
    assert bridge.pokes()[pokes:] == TAKE_2 and not p.sat
    assert len([line for line in said if line.startswith("Gefecht auf der Karte")]) == 2


def test_her_place_with_nobody_playing_it_is_a_load_too_and_she_takes_it_again():
    # a save of her place loaded while the eye kept no seat: the entry is gone, the AI type still 0
    bridge = Bridge()
    p, said = taken_over(bridge)
    p.step(view(3))
    pokes = len(bridge.pokes())
    p.step(view(3, entry=GONE, kind=0))
    assert bridge.pokes()[pokes:] == TAKE_2 and not p.sat
    assert len([line for line in said if line.startswith("Gefecht auf der Karte")]) == 2


def test_the_eyes_first_take_of_her_seat_is_no_second_coming_into_the_match():
    bridge = Bridge()
    p, said = player(bridge)
    p.step(view(1, entry=GONE))
    p.step(view(2, kept=1, wood=5))
    p.step(view(3, kept=1, wood=5))
    assert len([line for line in said if line.startswith("Gefecht auf der Karte")]) == 1
    assert len(bridge.builds()) == 1


def test_a_place_that_is_already_hers_and_that_daniel_named_is_played_without_a_write():
    bridge = Bridge()
    p, said = player(bridge, slot=2)
    p.step(view(200, wood=5))
    p.step(view(201, wood=5))
    assert not bridge.pokes()
    assert [b["mapper"] for b in bridge.builds()] == [80]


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
    p.step(view(1, kind=run.SAMURAI))  # the eye has put the entry in
    p.step(view(2, entry=GONE))  # the eye shows it as the computer player's again
    p.step(view(3, entry=GONE))
    # the AI type one above its computer player, then the entry gone
    assert bridge.writes() == [(KIND_2, run.SAMURAI), (ENTRY_2, GONE)]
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
    assert bridge.writes() == [(KIND_2, run.SAMURAI), (ENTRY_2, GONE)] * 2
    assert said.count("Platz 2 gebe ich dem eingebauten Computerspieler zurück.") == 1
    assert notes.events() == ["eye_mismatch", "place_given_back"] and not p.leaving


def test_a_place_the_eye_still_shows_as_hers_is_written_again_but_said_and_written_down_once():
    # the eye's next view can be from before her write: the place still reads as held there
    bridge, notes = Bridge(keep=40), Notes()
    p, said = player(bridge, journal=notes)
    for tick in (1, 2):
        p.step(view(tick))
    assert bridge.writes() == [(KIND_2, run.SAMURAI), (ENTRY_2, GONE)] * 2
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
    assert (
        "shc.start()" in text and "start_process" not in text and "shc.empty_command_file)" in text
    )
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
    assert bridge.pokes() == TAKE_2
    p.step(view(2))
    p.step(view(3, wood=5))
    built = len(bridge.builds())
    assert built == 1
    for tick in (4, 9000):
        p.step(view(tick, entry=GONE, screen=30))
    assert len(bridge.builds()) == built and bridge.pokes() == TAKE_2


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
    assert (tmp_path / "eye.lua").read_bytes() == (PATH.parent / "eye" / "eye.lua").read_bytes()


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

        @staticmethod
        def WaitForSingleObject(handle, how_long):
            return (
                0 if happened.get("game_gone") else 258
            )  # WinBase.h WAIT_OBJECT_0 and WAIT_TIMEOUT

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
            happened["send"] = args[0]
            happened["slot"] = args[-1]
            happened.setdefault("slots", []).append((args[-1], more.get("how")))
            happened["journal"] = more.get("journal")
            happened["since"] = more.get("since")
            happened["snapshot_ticks"] = more.get("snapshot_ticks")
            happened["release"] = more.get("release")
            happened["learnt"] = more.get("learnt")
            happened["seat_kept"] = more.get("seat_kept")
            happened["fills"] = more.get("fills")
            self.stopped = False

        def halt(self, tick, what):
            self.stopped = True

        def closing(self):
            happened["said_before_closing"] = len(happened["said"])

        def leave(self):
            happened.setdefault("left", []).append("a place that is no longer hers to play")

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

    def hold_seats(folder, slot, also=()):
        if seats_fail:
            raise OSError("the folder is read-only")
        happened["seats"].append(("held", slot, "games started before: %d" % happened["started"]))
        return ["the held file"]

    def release_seats(held, folder):
        happened["seats"].append(("released", list(held)))
        del held[:]

    monkeypatch.setattr(run, "load", load)
    monkeypatch.setattr(run, "say", happened["said"].append)
    monkeypatch.setattr(
        run, "start_recorder", lambda base: happened.setdefault("recorders", []).append("one")
    )
    monkeypatch.setattr(run, "only_one", lambda name: "lock handle")
    monkeypatch.setattr(run, "building_table", lambda: TABLE)
    monkeypatch.setattr(run.Eye, "look", lambda self: next(reads) or (None, None))
    monkeypatch.setattr(run, "COMMAND_LOG", str(tmp_path / "commands.txt"))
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
    begun = count("started")
    monkeypatch.setattr(shc, "start", lambda: begun() or "Spiel gestartet, Hauptmenue")
    monkeypatch.setattr(shc, "empty_command_file", count("emptied"))
    happened["code"] = run.main(list(argv))
    assert len(happened.get("recorders", ())) <= 1  # one for the whole time, however many matches
    return happened


def test_she_sends_no_command_into_a_game_that_has_ended(monkeypatch, tmp_path):
    # measured 24.12.2026 (team probe 5): the game was closed while she played three places, and her program went on
    # for minutes - every command of every place waited 20 seconds for an answer
    from selfaware.game.ucp import shc

    sent = []
    monkeypatch.setattr(shc, "senden", lambda commands: sent.append(commands) or ["an answer"])
    happened = starter_run(monkeypatch, tmp_path, [(view(1), 1)])
    assert happened["send"]([{"poke": 1}]) == ["an answer"]
    happened["game_gone"] = True
    with pytest.raises(hands.NoAnswer, match="the game has ended"):
        happened["send"]([{"poke": 1}])
    assert len(sent) == 1


def test_a_game_that_is_not_running_yet_has_not_ended():
    assert run.ended(None, None) is False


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
    lua.globals().core = game_memory.core(lua, memory)
    eye = lua.execute((PATH.parent / "eye" / "eye.lua").read_text(encoding="utf-8"))
    return eye.tick, folder


def test_she_reads_the_views_of_the_real_eye_one_after_the_other_through_one_handle(
    tmp_path, monkeypatch
):
    memory = {EYE_TICK: 318, EYE_VIEW: 14}
    tick, folder = real_eye(tmp_path, monkeypatch, memory)
    opened, really_open = [], shared_file.open_shared
    monkeypatch.setattr(
        shared_file, "open_shared", lambda path: opened.append(path) or really_open(path)
    )
    eye = run.Eye(str(folder / "eye.json"))
    assert eye.look() == (None, None)  # no file yet
    seen = []
    for screen in (14, 41, 14):  # the tick stands, the screen changes
        memory[EYE_VIEW] = screen
        tick()
        seen.append(eye.look())
        assert eye.look() is seen[-1]  # the same view is not taken apart again
    assert [shown["view"] for shown, _ in seen] == [14, 41, 14]
    assert len({run.mark(shown, 0) for shown, _ in seen}) == 3  # new even if the clock stood still
    assert len(opened) == 1


def test_a_view_the_eye_is_in_the_middle_of_writing_is_none(tmp_path):
    file = tmp_path / "eye.json"
    eye = run.Eye(str(file))
    file.write_text(json.dumps({"write": 8, **view(7), "written": 7}), encoding="utf-8")
    assert eye.look() == (None, None)  # the new view has only just begun to cover the old one
    file.write_text('{"write": 8, "vi', encoding="utf-8")
    assert eye.look() == (None, None)
    whole = {"write": 8, **view(8), "written": 8}
    file.write_text(json.dumps(whole) + "   ", encoding="utf-8")
    assert eye.look() == (whole, os.stat(file).st_mtime_ns)


def test_a_view_of_an_older_eye_that_puts_a_new_file_in_place_is_read_too(tmp_path):
    # the game loads the eye once: one started before she was brought up to date still writes that way
    file, side = tmp_path / "eye.json", tmp_path / "eye.json.tmp"
    eye = run.Eye(str(file))
    for tick in (7, 8, 9):
        side.write_text(json.dumps(view(tick)), encoding="utf-8")
        if file.exists():
            os.remove(file)
        os.rename(side, file)
        assert eye.look()[0] == view(tick)


class Notes:
    """Stands in for the journal: keeps what she writes down, in order, and refuses what the real one refuses. `known`
    are the lines of the record she has of a match, by the match's mark."""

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
        run.record.check(dict(fields, kind=kind))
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
    you = {"place": 1, "team": 1, "ai_type": 0, "current_ai": 0, "population": 4, "housing": 10}
    her = {
        "place": 2,
        "team": 2,
        "ai_type": run.SAMURAI,
        "current_ai": run.HER_COMPUTER,
        "population": 4,
        "housing": 10,
    }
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
        p.step(view(tick, wood=5))
    telling = [line for line in said if "Aufzeichnung" in line]
    assert telling == [
        "Zu dieser Partie habe ich keine Aufzeichnung. Ich übernehme Platz 2 und fange mit dem an, was dasteht."
    ]
    assert notes.events()[:3] == ["keep_found", "place_taken", "no_record"]
    assert len(notes.of("header")) == 1 and [b["mapper"] for b in bridge.builds()] == [80]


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
    record_of_it = lines_of(decision(9000, "refused", (102, 97)))
    notes = Notes({SEED: record_of_it})
    p, said = player(Bridge(), journal=notes)
    p.step(view(8960))
    assert (
        "Diese Partie wurde geladen. Ich habe Platz 2 wieder als besetzt eingetragen und spiele weiter."
        in said
    )


def test_a_loaded_match_on_a_humans_place_is_said_without_an_entry_she_did_not_write():
    taken = dict(TAKEN, how="told")
    record_of_it = [lines_of()[0], taken, decision(9000, "refused", (102, 97))]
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
    assert bridge.pokes() == TAKE_2 and p.how == "record"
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
        decision(50, "refused", (102, 97)),
        decision(60, "queued", (103, 97)),
        outcome(95, 60, "not_built", (103, 97)),
    )
    bridge = Bridge()
    p, said = player(bridge, journal=Notes({SEED: record_of_it}))
    p.step(town(8960))
    p.step(town(8961))
    assert [(b["x"], b["y"]) for b in bridge.builds()] == [(104, 97)]


def test_from_the_record_she_knows_again_which_buildings_the_map_has_no_place_for():
    record_of_it = lines_of(
        decision(50, "no_place", None), decision(60, "no_answer", None, wanted="BT_GRANARY")
    )
    bridge = Bridge()
    p, said = player(bridge, journal=Notes({SEED: record_of_it}))
    for tick in (8960, 8961, 8962):
        p.step(view(tick, wood=10, buildings={"2:26": 1, "2:1": 4}))
    assert p.no_place == {"BT_WOODCUTTERSHUT", "BT_GRANARY"}
    assert {s["mapper"] for s in bridge.searches()} == {72}  # neither a hut nor a granary: a farm
    # both are asked about again the next game month, as in the match itself (the third checker's P13, 25.12.2026: after
    # a restart or a load "no place" held for the rest of the match)
    assert p.full == p.no_place


def test_an_order_the_eye_had_not_confirmed_is_still_open_after_she_comes_back():
    # she had one hut and ordered the second; the match was saved before the eye showed it
    record_of_it = lines_of(decision(8950, "queued", (102, 97), have=1))
    notes = Notes({SEED: record_of_it})
    bridge = Bridge()
    p, said = player(bridge, journal=notes)
    for tick in (8960, 8961, 8962):
        p.step(town(tick, buildings={"2:3": 1}))
    assert (
        bridge.builds() == [] and notes.of("outcome") == []
    )  # still awaited, and not ordered a second time
    p.step(town(8970, wood=1, buildings={"2:3": 2}))
    confirmed = notes.of("outcome")[0]
    assert (confirmed["order_tick"], confirmed["result"]) == (8950, "confirmed")


def test_an_order_the_record_calls_confirmed_is_not_open_any_more():
    record_of_it = lines_of(
        decision(50, "queued", (102, 97)), outcome(70, 50, "confirmed", (102, 97))
    )
    bridge, notes = Bridge(), Notes({SEED: record_of_it})
    p, said = player(bridge, journal=notes)
    for tick in (8960, 8961):
        p.step(view(tick, wood=5, buildings={"2:3": 1}))
    assert [b["mapper"] for b in bridge.builds()] == [80]  # she goes on with the granary
    assert notes.of("outcome") == []  # and the hut is not written down as confirmed a second time


def test_the_outcome_of_a_recruit_order_does_not_close_a_build_order_of_the_same_tick():
    # the checker's finding R14 of 24.12.2026: both kinds of outcome name the tick of their order
    took = {
        "kind": "outcome",
        "tick": 8955,
        "order_tick": 8950,
        "unit_type": ARCHER,
        "number": 2,
        "result": "recruited",
    }
    notes = Notes({SEED: lines_of(decision(8950, "queued", (102, 97), have=1), took)})
    bridge = Bridge()
    p, said = player(bridge, journal=notes)
    for tick in (8960, 8961, 8962):
        p.step(town(tick, buildings={"2:3": 1}))
    assert bridge.builds() == [] and notes.of("outcome") == []  # the second hut is still awaited


def test_a_match_in_which_she_stopped_sending_stays_stopped_when_she_comes_back():
    # "Sie sendet in diesem Gefecht nichts mehr": starting her window again must not be a way around that stop
    stop = {"kind": "event", "tick": 60, "name": "stopped", "place": 2}
    record_of_it = lines_of(decision(60, "not_stamped", (102, 97)), stop)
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
    record_of_it = lines_of(decision(500, "refused", (102, 97)))
    bridge = Bridge()
    p, said = player(bridge, journal=Notes({SEED: record_of_it}))
    p.step(town(300))
    p.step(town(301))
    assert [(b["x"], b["y"]) for b in bridge.builds()] == [(102, 97)]


def test_on_another_place_than_the_record_names_she_takes_nothing_from_it():
    record_of_it = [
        lines_of()[0],
        dict(TAKEN, place=1, how="told"),
        decision(50, "refused", (102, 97)),
    ]
    bridge = Bridge()
    p, said = player(bridge, slot=2, journal=Notes({SEED: record_of_it}))
    p.step(town(8960))
    p.step(town(8961))
    assert [(b["x"], b["y"]) for b in bridge.builds()] == [(102, 97)]
    assert "Platz 2 übernommen (im Spiel bestätigt)." in said


def test_what_she_decided_while_she_held_another_place_says_nothing_about_this_one():
    # the checker's finding of 24.12.2026: place 2, then place 3 (no place there for a hut), then place 2 again - and she
    # left the hut out on place 2
    record_of_it = lines_of(
        decision(50, "refused", (102, 97)),
        dict(TAKEN, tick=400, place=3, how="told"),
        decision(450, "no_place", None),
        decision(460, "refused", (103, 97)),
        decision(470, "queued", (104, 97)),
        dict(TAKEN, tick=900),
    )
    bridge = Bridge()
    p, said = player(bridge, journal=Notes({SEED: record_of_it}))
    for tick in (8960, 8961):
        p.step(town(tick))
    assert p.no_place == set()
    assert [(b["x"], b["y"]) for b in bridge.builds()] == [
        (103, 97)
    ]  # (102,97) was refused on HER place


def test_coming_back_from_a_menu_at_the_tick_she_left_is_not_called_a_load():
    # the checker's finding of 24.12.2026: the record once reached tick 5000, the match was loaded at 1000 - and after
    # that every visit to a menu was called a load
    record_of_it = lines_of(
        decision(5000, "refused", (102, 97)),
        {"kind": "event", "tick": 1000, "name": "resumed", "segment": 2},
        dict(TAKEN, tick=1000),
        {"kind": "event", "tick": 1200, "name": "match_left"},
    )
    p, said = player(Bridge(), journal=Notes({SEED: record_of_it}))
    p.step(view(1201))
    assert "Diese Partie kenne ich aus meiner Aufzeichnung. Ich spiele Platz 2 weiter." in said
    assert not [line for line in said if "geladen" in line]


def two_ways():
    """Her record of a match: way A to tick 5000, where the game refused her (102,97) at tick 3000; the save of tick
    1000 loaded, and on way B the game refused her (102,100) at tick 1500."""
    return lines_of(
        decision(3000, "refused", (102, 97)),
        decision(5000, "no_place", None, wanted="BT_HOVEL"),
        {"kind": "event", "tick": 1000, "name": "resumed", "segment": 2, "parent": 1},
        dict(TAKEN, tick=1000),
        decision(1500, "refused", (103, 97)),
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
        p.step(town(tick, kept=kept))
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
        (103, 97)
    ]  # (102,97) was refused on THIS way


def test_without_a_sign_of_a_load_she_goes_on_from_the_way_she_was_last_in():
    # back from a menu. An earlier way of the match told of this tick too; that alone is no sign of a load.
    p, said, notes, bridge = in_way_b_then(kept=0)
    assert notes.grew_out_of == 2
    assert not [line for line in said if "geladen" in line]
    assert [(b["x"], b["y"]) for b in bridge.builds()] == [
        (102, 97)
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
        p.step(view(tick, wood=5))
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
    assert len(notes.of("header")) == 1 and [b["mapper"] for b in bridge.builds()] == [80]


def test_a_record_whose_decisions_she_cannot_read_gives_her_nothing_and_she_plays_from_what_stands():
    spoiled = {"kind": "decision", "tick": 50, "wanted": "BT_HOVEL"}  # no answer in it
    bridge = Bridge()
    p, said = player(
        bridge, journal=Notes({SEED: lines_of(decision(40, "refused", (102, 97)), spoiled)})
    )
    for tick in (8960, 8961):
        p.step(town(tick))
    assert len([line for line in said if "nicht ganz lesen" in line]) == 1
    assert [(b["x"], b["y"]) for b in bridge.builds()] == [
        (102, 97)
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
    costs = {code: COSTS[TABLE[code]["laufzeit"]] for code in run.PLAN + run.STORES}
    prices = {name: SALE_WORDS[ware] / 5 for ware, name in run.works.NAMES.items()}
    told = {run.works.NAMES[ware]: gold for ware, gold in KNOWN.items()}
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
        {"tick": 3, "name": "prices_read", "prices": prices},
        {"tick": 3, "name": "deposits_read", "stone": 0, "iron": 0},
        {"tick": 3, "name": "experience_read", "months": 0, "worth": told},
    ]


def test_a_build_order_is_written_down_with_her_numbers_and_then_what_came_of_it():
    notes = Notes()
    p, said = taken_over(Bridge(), journal=notes)
    p.step(town(3))
    assert notes.of("decision") == [
        {
            "tick": 3,
            "wanted": "BT_WOODCUTTERSHUT",
            "purpose": "wood",
            "because": run.growth.state(town(3), 2, p.types),
            "around": [100, 100],
            "place": [102, 97],
            "answer": "queued",
        }
    ]
    assert notes.of("outcome") == []
    p.step(town(9, wood=1, buildings={"2:3": 1}))
    assert notes.of("outcome") == [
        {
            "tick": 9,
            "order_tick": 3,
            "wanted": "BT_WOODCUTTERSHUT",
            "place": [102, 97],
            "result": "confirmed",
        }
    ]


def test_an_order_the_eye_never_shows_is_written_down_as_not_built():
    notes = Notes()
    p, said = taken_over(Bridge(), journal=notes, order_ticks=30)
    p.step(town(3))
    p.step(town(40))
    assert [(o["order_tick"], o["result"]) for o in notes.of("outcome")] == [(3, "not_built")]


@pytest.mark.parametrize(
    "bridge, answer, place",
    [
        (lambda: Bridge(refuse=1), "refused", [102, 97]),
        (
            lambda: Bridge(free=0),
            "tree_full",
            None,
        ),  # no place at the tree: her next hut goes to another one
        (lambda: Bridge(unstamped=True), "not_stamped", [102, 97]),
    ],
)
def test_what_the_game_answered_to_a_build_is_written_down(bridge, answer, place):
    notes = Notes()
    p, said = taken_over(bridge(), journal=notes)
    p.step(town(3))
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
    p = run.Player(Bridge(), TABLE, lambda name: TREES, said.append, journal=journal, known=KNOWN)
    for tick, more in (
        (1, {"entry": GONE}),
        (2, {}),
        (3, {}),
        (9, {"buildings": {"2:3": 1}}),
    ):
        p.step(town(tick, **more))
    p.closing()
    (file,) = tmp_path.iterdir()
    lines = run.record.read(str(file))
    assert [line["kind"] for line in lines] == ["header"] + ["event"] * 8 + [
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
        "prices_read",
        "deposits_read",
        "experience_read",
        "game_closed",
    ]
    assert lines[0]["game"] == GAME and [place["place"] for place in lines[0]["places"]] == [1, 2]


def test_what_a_match_teaches_is_kept_when_the_game_ends_and_a_broken_record_keeps_her_from_nothing(
    monkeypatch,
):
    kept, said = [], []

    def read(path):
        if path == "broken":
            raise EOFError("cut off")
        return [{"match": path}]

    monkeypatch.setattr(run.taught, "read", read)
    monkeypatch.setattr(run.taught, "keep", lambda found, folder: kept.append((found, folder)))
    monkeypatch.setattr(run.taught, "tell", lambda match: "told " + match["match"])
    run.learn(["broken", "whole"], said.append)
    assert kept == [([{"match": "whole"}], run.LEARNED)]
    assert len(said) == 2 and "broken" in said[0] and said[1] == "told whole"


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
    assert happened["recorders"] == ["one"]  # the one who writes the matches down comes with her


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


def test_an_order_she_cannot_give_the_eye_is_said_and_her_players_are_told(monkeypatch, tmp_path):
    # without the order the eye hands every held place back to its computer player (ai/eye/eye.lua, keep_seats)
    views = [(view(1, screen=41), 1), (view(5), 2)]
    happened = starter_run(monkeypatch, tmp_path, views, seats_fail=True)
    telling = [line for line in happened["said"] if "nicht nennen" in line]
    assert telling == [
        "Ich kann dem Auge im Spiel meine Plätze nicht nennen (the folder is read-only). Es gäbe jeden Platz eines "
        "Computerspielers, den ich übernehme, sofort an ihn zurück. Ich spiele darum nur Plätze, auf denen kein "
        "Computerspieler sitzt."
    ]
    assert happened["seat_kept"] is False
    assert happened["stepped"] == [(5, "A", 14)] and happened["code"] == 0


def test_with_her_order_given_her_players_are_told_that_their_seats_are_kept(monkeypatch, tmp_path):
    assert starter_run(monkeypatch, tmp_path, A_MENU)["seat_kept"] is True


def test_without_her_order_for_the_eye_she_takes_no_computer_players_place():
    bridge, notes = Bridge(), Notes()
    p, said = player(bridge, journal=notes, seat_kept=False)
    for tick in (700, 701, 702):
        p.step(view(tick, entry=GONE))
    assert bridge.pokes() == [] and bridge.builds() == []
    assert [line for line in said if "nicht nennen" in line] == [
        "Platz 2 ist der Platz eines Computerspielers. Ich kann dem Auge im Spiel meine Plätze nicht nennen; es gäbe "
        "ihn sofort an den Computerspieler zurück. Ich spiele ihn nicht."
    ]
    assert not [line for line in said if "übernimmt" in line]
    assert "seat_not_kept" in notes.events()


def test_without_her_order_for_the_eye_a_place_she_already_held_is_not_played_either():
    # the eye will hand it back to its computer player: she must not build for a place that is not hers a tick later
    bridge = Bridge()
    p, said = player(bridge, seat_kept=False)
    for tick in (700, 701, 702):
        p.step(view(tick))  # entry 1 and AI type 0: held
    assert bridge.pokes() == [] and bridge.builds() == []


def test_without_her_order_for_the_eye_she_still_plays_a_place_no_computer_player_sits_on():
    bridge = Bridge()
    p, said = player(bridge, slot=2, seat_kept=False)
    for tick in (700, 701, 702):
        p.step(view(tick, sits=HUMANS, wood=5))
    assert [b["mapper"] for b in bridge.builds()] == [80]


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
    texts = {
        "baeume.txt": TREES,
        "lagebild.txt": units % tick,
        "gebaeude.txt": BUILDING_TABLE,
        "feuer.txt": "x y\n",
    }
    texts["rohstoffe.txt"] = NO_DEPOSITS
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
        p.step(view(3, wood=5))
    assert [b["mapper"] for b in bridge.builds()] == [
        80
    ]  # the granary of this view went out all the same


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


# --- every place that shows SamurAI (24.12.2026: Daniel and SamurAI against a team that "hat auch eine samurai") ---

FOUR_KEEPS = {
    1: (73, 207),
    2: (131, 268),
    3: (272, 139),
    4: (322, 198),
}  # source: measured 24.12.2026 20:04 on Green Haven (SAI_2026-12-24_team_probe1.txt)
SNAKE = (3, 2)  # source: measured there - the Snake's place read AI type 3 and computer player 2


def team_view(tick, entries=(GONE, GONE), screen=14, seed=SEED, teams=(1, 1, 2, 2), counts=None):
    """A view of the eye with four castles as in tonight's probe: the human on place 1, SamurAI on places 2 and 3 (their
    human entries as given), the Snake on place 4; teams as the eye shows them (None: an eye that shows none)."""
    sits = [HUMANS, HERS, HERS, SNAKE]
    entry = [1, entries[0], entries[1], GONE]
    players = []
    for index in range(4):
        hers = (
            entry[index] == 1 and sits[index][1] != 0
        )  # by her two writes the AI type of her place reads 0
        one = {
            "slot": index + 1,
            "ai_type": 0 if hers else sits[index][0],
            "current_ai": sits[index][1],
            "human_entry": entry[index],
            "goods": [0, 50] + [0] * 22,
            "population": 4,
            "housing": 10,
            "tax_level": 3,
            "rations": 2,
            "popularity": 6000,
        }
        one.update(dict.fromkeys(situation.PARTS + ("pop_tax",), 0))
        if teams is not None:
            one["team"] = teams[index]
        players.append(one)
    units = {"%d:1" % place: 4 for place in (1, 2, 3, 4)}
    units.update(counts or {})
    built = {"%d:41" % place: 1 for place in (1, 2, 3, 4)}
    return {
        "tick": tick,
        "view": screen,
        "map": "Green Haven",
        "seed": seed,
        "seats_kept": 0,
        "players": players,
        "units": units,
        "buildings": built,
    }


def seats(bridge=None, slot=None):
    """Her program's players against the bridge's stand-in: gives the Seats, every line said and each place's notes."""
    bridge = bridge or Bridge(keeps=FOUR_KEEPS)
    said, notes = [], {}

    def make(place, how, speak):
        notes[place] = Notes()
        return run.Player(
            bridge, TABLE, lambda name: TREES, speak, slot=place, how=how, journal=notes[place]
        )

    return run.Seats(make, said.append, slot), said, notes, bridge


def test_her_program_plays_every_place_that_shows_samurai_each_with_its_own_notes():
    table, said, notes, bridge = seats()
    table.step(team_view(1))
    table.step(team_view(2, entries=(1, 1)))
    table.step(team_view(3, entries=(1, 1)))
    assert sorted(table.players) == [2, 3]
    assert bridge.pokes() == [
        hands.HUMAN_ENTRY + 2 * 4,
        hands.ai_type_address(2),
        hands.HUMAN_ENTRY + 3 * 4,
        hands.ai_type_address(3),
    ]  # each place taken by its two writes
    for place in (2, 3):
        taken = [e for e in notes[place].of("event") if e["name"] == "place_taken"]
        assert [(e["place"], e["how"]) for e in taken] == [(place, "shown")]
    assert "Platz 2: Platz 2 übernommen (im Spiel bestätigt)." in said
    assert "Platz 3: Platz 3 übernommen (im Spiel bestätigt)." in said


def test_each_of_her_places_builds_at_its_own_keep():
    table, said, notes, bridge = seats()
    for tick, entries in ((1, (GONE, GONE)), (2, (1, 1)), (3, (1, 1)), (4, (1, 1))):
        table.step(team_view(tick, entries))
    assert table.players[2].home == FOUR_KEEPS[2] and table.players[3].home == FOUR_KEEPS[3]
    senders = sorted({c["player"] for c in bridge.sent if "baue" in c})
    assert senders == [2, 3]


def test_when_one_of_her_places_is_stopped_for_a_command_without_her_stamp_they_all_stop():
    # the warning may have been about any place's order: the bridge names no place in it
    class OnlyPlaceTwo(Bridge):
        def reply(self, c):
            self.unstamped = c.get("player") == 2 and "baue" in c
            return Bridge.reply(self, c)

    table, said, notes, bridge = seats(OnlyPlaceTwo(keeps=FOUR_KEEPS))
    for tick, entries in ((1, (GONE, GONE)), (2, (1, 1)), (3, (1, 1)), (4, (1, 1))):
        table.step(team_view(tick, entries))
    assert table.players[2].stopped and table.players[3].stopped
    halts = [line for line in said if line.startswith("Platz 3: ") and "HALT" in line]
    assert (
        len(halts) == 1 and "Ein Befehl eines ihrer Plätze ging ohne SamurAIs Absender" in halts[0]
    )
    sent = len(bridge.sent)
    table.step(team_view(5, (1, 1)))
    assert len(bridge.sent) == sent
    for place in (2, 3):
        assert "stopped" in notes[place].events()


def test_she_says_once_which_places_she_plays_and_who_is_on_whose_side():
    table, said, notes, bridge = seats()
    for tick in (1, 2, 3):
        table.step(team_view(tick))
    naming = [line for line in said if line.startswith("In diesem Gefecht spiele ich")]
    assert naming == [
        "In diesem Gefecht spiele ich die Plätze 2 und 3. Platz 2 ist im Team mit Platz 1; Platz 3 ist im Team mit "
        "Platz 4."
    ]


def test_with_an_eye_that_shows_no_teams_she_names_her_places_only():
    table, said, notes, bridge = seats()
    table.step(team_view(1, teams=None))
    assert "In diesem Gefecht spiele ich die Plätze 2 und 3." in said


def test_with_one_samurai_her_lines_carry_no_place_in_front():
    bridge = Bridge()
    table, said, notes, bridge = seats(bridge)
    table.step(view(1, entry=GONE))
    table.step(view(2))
    assert "Platz 2 übernommen (im Spiel bestätigt)." in said
    assert not [line for line in said if line.startswith("In diesem Gefecht spiele ich")]


def test_a_place_daniel_named_is_the_only_one_she_plays():
    table, said, notes, bridge = seats(slot=3)
    table.step(team_view(1))
    table.step(team_view(2, entries=(GONE, 1)))
    assert sorted(table.players) == [3]
    assert bridge.pokes() == [hands.HUMAN_ENTRY + 3 * 4, hands.ai_type_address(3)]
    assert [e["how"] for e in notes[3].of("event") if e["name"] == "place_taken"] == ["told"]


def test_without_a_place_that_shows_samurai_one_player_looks_for_her_place():
    table, said, notes, bridge = seats(Bridge())
    table.step(view(1, entry=GONE, sits=RATS))
    assert sorted(table.players, key=str) == [None]
    assert (
        len(
            [
                line
                for line in said
                if line.startswith("Ich finde meinen Platz in dieser Partie nicht.")
            ]
        )
        == 1
    )


def test_the_trouble_of_one_place_does_not_stop_the_other_and_is_said_once():
    # the bridge does not answer the first write of place 2; place 3 goes on
    table, said, notes, bridge = seats(Bridge(keeps=FOUR_KEEPS, silent={"poke": 1}))
    table.step(team_view(1))
    table.step(team_view(2, entries=(GONE, 1)))
    table.step(team_view(3, entries=(1, 1)))
    trouble = [line for line in said if "Das ging nicht" in line]
    (line,) = [re.sub(r", hands\.py Zeile \d+", "", text) for text in trouble]
    assert line != trouble[0], "her line names the place in the code"
    assert line == (
        "Platz 2: Takt 1: Das ging nicht (NoAnswer: POKE 0x0191DE18). SamurAI versucht es mit den nächsten Ansichten "
        "wieder."
    )
    assert table.players[2].sat and table.players[3].sat


def test_a_place_that_no_longer_shows_samurai_is_left_and_its_record_says_so():
    table, said, notes, bridge = seats()
    table.step(team_view(1))
    table.step(team_view(2, entries=(1, 1)))
    gone = team_view(3, entries=(1, 1))
    gone["players"][2].update(
        ai_type=SNAKE[0], current_ai=SNAKE[1]
    )  # the next match: place 3 is another lord's
    gone["seed"] = OTHER_SEED
    table.step(gone)
    assert sorted(table.players, key=str) == [2]
    assert notes[3].events()[-1] == "match_left"


def test_allies_are_the_places_with_the_same_team_number_that_hold_a_keep():
    seen = team_view(1)
    seen["players"].append(
        {"slot": 5, "team": 1, "ai_type": 0, "current_ai": 0, "human_entry": GONE}
    )  # no keep
    assert run.allies(seen) == {1: [2], 2: [1], 3: [4], 4: [3]}
    assert run.allies(team_view(1, teams=None)) == {}


def test_an_empty_table_of_the_eye_reads_as_an_empty_table(tmp_path):
    # measured 24.12.2026 20:04: at tick 23 with four castles the eye's units were a list, and she lost that view
    path = tmp_path / "eye.json"
    path.write_text(
        json.dumps({"tick": 23, "view": 14, "units": [], "buildings": [], "players": []}),
        encoding="utf-8",
    )
    seen, written = run.Eye(str(path)).look()
    assert seen["units"] == {} and seen["buildings"] == {}


# --- her castle beyond building: the tax, the rations, recruits, and her fighters (Daniel 24.12.2026: "mit meiner ki
# zu spielen gegen ein anderes team") ---

MONK, ARCHER, SWORDSMAN, LORD, SPEARMAN = (
    37,
    70,
    75,
    55,
    24,
)  # source: ai/brain/situation.py MELEE, RANGED and LORD
UNIT_HEAD = "nr besitzer typ x y leben zustand zieleinheit laufx laufy nahziel"  # some of the columns of abzug/lagebild.txt (ai/record/tables.py)
POST = {"2:8": 1}  # a mercenary post of hers (building type 8)
HIS_POST = {"1:8": 1}
ON_HIS_WAY = 109  # source: team probe 4 (24.12.2026) - a peasant walking to the post read this state; one walking to a
# workplace reads it too, so it only says: neither at the fire nor at the keep
AT_THE_FIRE = situation.AT_THE_FIRE[1]  # a peasant sitting at the camp fire


OPEN, WALLED = "ff:0:0:0:8:0", "0:0:0:100:8:0"  # two words of the bridge's map of ways


class World:
    """What the bridge's files hold: the trees, and every unit of the map as a test sets them - (number, owner, type,
    x, y) each, standing with nothing to do, or with (state, walk x, walk y) behind, and behind those whom it strikes at.
    `broken` makes the table of units one she cannot read."""

    def __init__(self):
        self.tick, self.units, self.broken = 0, [], False
        self.buildings = []  # (number, owner, type, x, y, door x, door y) each
        # the numbers of the buildings that burn, and the parts of stockpiles - (number, owner, x, y, ware, pieces,
        # limit) each. With neither the table has the older columns only, as most tests need it
        self.fires, self.parts = set(), None
        self.heaps = []  # the stone piles of quarries: (number, owner, x, y, stones on it) each
        self.flames = []  # the tiles that burn
        self.trees = TREES
        self.resources = NO_DEPOSITS
        self.walls, self.asked_ways = (
            set(),
            ((0, 0), (0, 0)),
        )  # tiles that carry a wall; the rectangle asked for

    def __call__(self, name):
        if name == "lagebild.txt":
            head = "nr besitzer unbekannt" if self.broken else UNIT_HEAD
            rows = []
            for unit in self.units:
                state, walk_x, walk_y, *struck = unit[5:] or (1, unit[3], unit[4])
                health = run.army.FIGHT["health"].get(unit[2], 10000)
                row = unit[:5] + (health, state, walk_x, walk_y, *(struck or (0,)))
                rows.append("%d %d %d %d %d %d %d 0 %d %d %d" % row)
            return "\n".join(["tick %d" % self.tick, head] + rows) + "\n"
        if name == "gebaeude.txt":
            if self.parts is None and not self.fires and not self.heaps:
                rows = ["%d %d %d %d %d 100 %d %d" % building for building in self.buildings]
                return "\n".join(["nr besitzer typ x y leben ex ey"] + rows) + "\n"
            rows = [
                "%d %d %d %d %d 100 %d %d %d 0 0 0" % (b + (1 if b[0] in self.fires else 0,))
                for b in self.buildings
            ]
            rows += ["%d %d 10 %d %d 100 0 0 0 %d %d %d" % part for part in self.parts or ()]
            rows += ["%d %d 21 %d %d 0 0 0 0 4 %d 48" % heap for heap in self.heaps]
            head = "nr besitzer typ x y leben ex ey feuer ware vorrat grenze"
            return "\n".join([head] + rows) + "\n"
        if name == "rohstoffe.txt":
            return self.resources
        if name == "wegkarte.txt":
            return self.way_map()
        if name == "feuer.txt":
            return "\n".join(["x y", *("%d %d" % tile for tile in self.flames)]) + "\n"
        return self.trees

    def way_map(self):
        """The bridge's map of ways for the rectangle last asked for: open ground - every step can be made -, and a wall
        bit where a wall of `walls` stands."""
        (x0, y0), (x1, y1) = self.asked_ways
        rows = [
            " ".join(WALLED if (x, y) in self.walls else OPEN for x in range(x0, x1 + 1))
            for y in range(y0, y1 + 1)
        ]
        return (
            "\n".join(["tick %d x0=%d y0=%d x1=%d y1=%d" % (self.tick, x0, y0, x1, y1)] + rows)
            + "\n"
        )


def counted(units):
    """The eye's count of these units: "owner:type" -> number."""
    counts = {}
    for unit in units:
        key = "%d:%d" % (unit[1], unit[2])
        counts[key] = counts.get(key, 0) + 1
    return counts


def scene(tick, world, units=(), **more):
    """A view of two castles whose counts fit the units the test names, and the bridge's table of them. No wood by
    default: she builds nothing, so that what she sends is about the matter of the test. Her peasants are counted
    from the units named unless the test gives their number: then the list holds so many of them, the ones not named
    sitting at the camp fire. Her lord is always in the list: the list of a match is never empty, and an empty one
    reads as "could not be had"."""
    units = list(units)
    if not [unit for unit in units if unit[1:3] == (2, LORD)]:
        units.append((7, 2, LORD, HOME[0], HOME[1]))
    named = len([unit for unit in units if unit[1:3] == (2, 1)])
    fire = (HOME[0] + 3, HOME[1] + 11)
    for extra in range(more.get("peasants", named) - named):
        units.append((300 + extra, 2, 1, fire[0], fire[1], AT_THE_FIRE, fire[0], fire[1]))
    world.tick, world.units = tick, units
    more.setdefault("wood", 0)
    more["workers"] = dict(counted(units), **more.get("workers", {}))
    more.pop("peasants", None)
    return view(tick, **more)


def team_scene(tick, world, units=()):
    """The same for the four castles of the team match: she holds places 2 and 3."""
    world.tick, world.units = tick, list(units)
    return team_view(tick, entries=(1, 1), counts=counted(units))


def recruits(count, first=200):
    """Peasants of hers on their way to the post."""
    return [
        (first + i, 2, 1, HOME[0], HOME[1] + 9, ON_HIS_WAY, HOME[0], HOME[1] + 9)
        for i in range(count)
    ]


def archers(count, first=60):
    return [(first + i, 2, ARCHER, HOME[0] + i, HOME[1]) for i in range(count)]


def seated(bridge=None, world=None, first=None, **more):
    """She holds place 2 of a match of two castles and has taken stock: the next view is one she plays. `first` is
    what her castle shows at these first views, as view() takes it (the books of her first month begin there)."""
    bridge, world = bridge or Bridge(), world or World()
    bridge.world = world
    said, notes, locked = [], Notes(), []
    more.setdefault("lock", lambda tick, units, place: locked.append((tick, len(units), place)))
    more.setdefault("known", KNOWN)
    p = run.Player(bridge, more.pop("table", TABLE), world, said.append, journal=notes, **more)
    first = dict({"wood": 0}, **(first or {}))
    p.step(view(1, entry=GONE, **first))
    for _taken_then_stock in (1, 2):
        p.step(view(2, **first))
    del bridge.sent[:], said[:]
    return p, said, notes, bridge, world, locked


def laid_out(p, way=(1, 1), places=2):
    """The ground for her workshops as Player.lay_out leaves it (played through in test_workshops.py): a place for the
    armoury, and beside it places whose man walks `way` - tiles to the wood, tiles to the armoury. One tile each way a
    spear leaves 11.7 gold a month and a bow 8.8; the shares of their price are 5.8 and 7.5."""
    store, *shops = [(HOME[0] + 30, HOME[1] + 30 + 5 * i) for i in range(places + 1)]
    ways = dict.fromkeys(shops, way)
    p.shop_plan = types.SimpleNamespace(blocks=(), store=store, ways=ways, places=[store, *shops])
    p.shop_month = 0


def test_an_order_to_run_stands_in_the_record_and_the_look_goes_on():
    p, _said, notes, *_ = seated()
    asked, at = [], (HOME[0] + 9, HOME[1])
    p.hands.order = lambda told: asked.extend(told) or [run.hands.Told("queued", at)] * len(told)
    because = {"reason": "strike_lord", "place": 1}
    walks = dict(verb="move", mode="strike", units=[30], to=at, because=because)
    p.hand_on(40, [dict(walks, runs=True), dict(walks, units=[31])], {30: HOME, 31: HOME})
    assert [(units, what) for units, what, _ in asked] == [([30], "run"), ([31], "walk")]
    runs, goes = orders(notes, "move")
    assert runs["runs"] is True and "runs" not in goes and runs["to"] == goes["to"] == list(at)


def test_who_goes_at_a_lord_hears_it_standing_and_everybody_else_as_he_is():
    p, _said, notes, *_ = seated()
    asked = []
    p.hands.order = lambda told: (
        asked.extend(told) or [run.hands.Told("queued", None, 1)] * len(told)
    )
    p.council.struck = {900: (40, 0), 701: (40, 0)}
    for target, reason in ((900, "strike_lord"), (701, "strike_guards")):
        because = {"reason": reason, "place": 1}
        order = dict(verb="attack", mode="strike", units=[30], target=target, because=because)
        p.hand_on(40, [order], {30: HOME})
    assert [what for _units, what, _aim in asked] == ["storm", "unit"]
    assert p.council.struck == {900: (40, 1), 701: (40, 1)}, "both stand in the queue"
    assert [o["target"] for o in orders(notes, "attack")] == [900, 701]


def test_on_a_way_over_his_walls_nobody_stops_in_sight_of_who_guards_them():
    p, *_ = seated()
    asked, because = [], {"reason": "strike_lord", "place": 1}
    p.hands.order = lambda told: (
        asked.extend(told) or [run.hands.Told("queued", None, 1)] * len(told)
    )
    squad = run.army.strike.Squad([30, 31], 1, [HOME], 0)
    p.council.strikes.squads, order = [squad], dict(verb="attack", mode="strike", target=900)
    for storm, units, hears in (
        (None, [30, 31], "storm"),
        (types.SimpleNamespace(over=False), [30, 31], "storm"),
        (types.SimpleNamespace(over=True), [30, 31], "unit"),
        (types.SimpleNamespace(over=True), [30, 32], "storm"),  # one of them goes on foot
    ):
        squad.storm = storm
        p.hand_on(40, [dict(order, units=units, because=because)], dict.fromkeys(units, HOME))
        assert asked.pop()[:2] == (units, hears)


def test_before_an_order_goes_out_her_quick_hand_lets_go_of_whom_it_is_for():
    p, *_ = seated()
    p.press, seen = run.hands.Press(None), []
    goal, theirs = run.hands.Goal("unit", 900, True), p.slot + 1
    p.press.out = {p.slot: {30: goal, 31: goal}, theirs: {40: goal}}
    p.press.stays = {p.slot: {32: HOME}, theirs: {41: HOME}}
    p.hands.order = lambda told: (
        seen.append((dict(p.press.out), dict(p.press.stays)))
        or [run.hands.Told("queued", HOME)] * len(told)
    )
    walk = dict(verb="move", mode="strike", units=[30], to=HOME)
    walk["because"] = {"reason": "strike_waits", "place": 1}
    p.hand_on(40, [walk], {30: HOME})
    assert seen == [({p.slot: {31: goal}, theirs: {40: goal}}, {p.slot: {}, theirs: {41: HOME}})]


def test_whom_she_stopped_before_an_order_stands_in_the_record():
    p, _said, notes, *_ = seated()
    at = (HOME[0] + 9, HOME[1])
    walk = dict(verb="move", mode="strike", units=[30, 31], to=at)
    walk["because"] = {"reason": "strike_waits", "place": 1}
    for stopped in (([30], 17), None):
        p.hands.stopped = stopped
        p.hands.order = lambda told: [run.hands.Told("queued", at)] * len(told)
        p.hand_on(40, [walk], {30: HOME, 31: HOME})
    (halted,) = [event for event in notes.of("event") if event["name"] == "halted"]
    assert (halted["units"], halted["ticks"]) == ([30], 17)


def monks(count, at=HOME, owner=2, first=30):
    return [(first + i, owner, MONK, at[0] + i, at[1]) for i in range(count)]


def his_army(count=12):
    """An army of place 1 on its way to her: nearer to her keep than to any other, and not there yet."""
    return monks(count, (HOME[0] + 60, HOME[1]), owner=1, first=400)


def orders(notes, verb=None):
    return [o for o in notes.of("order") if verb in (None, o["verb"])]


def test_the_mercenary_post_closes_her_opening():
    # until 25.12.2026 it came with her tenth inhabitant, before her huts, farms and hovels
    people = {"population": 30, "housing": 42, "workers": STAFF}
    p, said, notes, bridge, world, locked = seated()
    p.step(scene(3, world, wood=10, buildings=dict(AFTER_OPENING, **{"2:8": 0}), **people))
    assert kinds_built(bridge) == ["BT_MERCENARYPOST"]
    p, said, notes, bridge, world, locked = seated()
    lacks_a_farm = dict(AFTER_OPENING, **{"2:8": 0, "2:32": 6})
    p.step(scene(3, world, wood=10, buildings=lacks_a_farm, **people))
    assert kinds_built(bridge) == ["BT_APPLEFARM"]


def test_the_tax_is_set_once_when_her_rule_names_another_level_than_the_eye_shows():
    p, said, notes, bridge, world, locked = seated()
    p.step(scene(3, world, popularity=100, spare=2))
    assert bridge.levels() == [(hands.TAX, 7)]  # two points a week to spare pay for level 7
    p.step(
        scene(4, world, popularity=100, spare=2)
    )  # the eye does not show the new level yet: not asked again
    assert bridge.levels() == [(hands.TAX, 7)]
    p.step(scene(5, world, popularity=100, spare=2, tax=7))
    assert bridge.levels() == [(hands.TAX, 7)]
    assert said == [
        "Takt 3: stellt die Steuer von Stufe 3 auf Stufe 7. Zweck: %s. Beliebtheit 100, ohne Steuer +2.0 je "
        "Woche." % run.PURPOSE_TEXT["reserve"]
    ]
    assert orders(notes, "tax") == [
        {
            "tick": 3,
            "verb": "tax",
            "purpose": "reserve",
            "level": 7,
            "because": {"popularity": 10000, "change": 200, "growing": True, "shown": 3},
            "answer": "queued",
        }
    ]


@pytest.mark.usefixtures("archers_due")
def test_the_tax_names_what_the_gold_is_for_the_fighters_she_needs_or_her_reserve():
    # the second checker's P10: with every fighter she needed there the tax still read "gold for the fighters she
    # needs"
    p, said, notes, bridge, world, locked = seated()
    p.step(scene(3, world, popularity=100, spare=2, buildings=POST))  # her guard is not complete
    assert orders(notes, "tax")[0]["purpose"] == "gold"
    assert [line for line in said if "Zweck: %s." % run.PURPOSE_TEXT["gold"] in line]
    p, said, notes, bridge, world, locked = seated()
    full = archers(ARCHERS_HOME)
    p.step(scene(3, world, full, popularity=100, spare=2, buildings=POST))
    assert orders(notes, "tax")[0]["purpose"] == "reserve"
    assert [line for line in said if "Zweck: %s." % run.PURPOSE_TEXT["reserve"] in line]


def test_a_level_the_game_did_not_carry_out_is_asked_for_again_in_the_next_game_week():
    # a queued command is not an effect (hands.py); the second checker's P14: one command in 300 views
    p, said, notes, bridge, world, locked = seated()
    p.step(scene(3, world, popularity=100, spare=2))
    p.step(scene(4, world, popularity=100, spare=2))  # the eye still shows level 3: not asked again
    assert bridge.levels() == [(hands.TAX, 7)]
    p.step(scene(run.economy.WEEK_TICKS + 1, world, popularity=100, spare=2))
    assert bridge.levels() == [(hands.TAX, 7)] * 2


def test_whether_her_castle_grows_is_settled_once_a_month_and_a_new_hovel_does_not_turn_the_tax():
    # the second checker's P9: in team probe 12 the tax went 3-4-3-4-3-5 within 200 ticks, as hovels came and filled
    full = {"population": 10, "housing": 10, "popularity": 60}
    p, said, notes, bridge, world, locked = seated(first=full)
    p.step(
        scene(MONTH + 1, world, **full)
    )  # a month without growth, her houses are full: low taxes
    assert taxes(bridge) == [run.economy.LOW_TAX]
    roomy = dict(full, housing=18, tax=run.economy.LOW_TAX)  # a hovel has come: there is room again
    p.step(scene(MONTH + 2, world, **roomy))
    p.step(scene(MONTH + 300, world, **roomy))
    assert taxes(bridge) == [run.economy.LOW_TAX]  # the month runs on as it was settled
    p.step(
        scene(2 * MONTH + 1, world, **dict(roomy, population=12))
    )  # it grew: no tax, so that people come
    assert taxes(bridge) == [run.economy.LOW_TAX, run.economy.NO_TAX]


def test_with_nothing_to_spare_she_takes_no_tax_however_popular_she_is():
    # her first rule set level 11 at popularity 100 and let it fall to 60 (measured 24.12.2026, team probe 4)
    p, said, notes, bridge, world, locked = seated()
    p.step(scene(3, world, popularity=100))
    assert bridge.levels() == []
    p.step(scene(4, world, popularity=100, tax=11))  # a level somebody else set: back to no tax
    assert bridge.levels() == [(hands.TAX, 3)]


def test_while_her_castle_grows_and_her_popularity_is_below_the_top_speed_of_arrivals_she_takes_no_tax():
    # shc-lexicon popularity_rules.json arrivals: the peasant clock runs fastest from a popularity of 95
    p, said, notes, bridge, world, locked = seated()
    p.step(scene(3, world, popularity=94, spare=2))
    assert bridge.levels() == []
    p.step(scene(4, world, popularity=94, spare=2, tax=7))  # a tax that stands there is taken away
    assert bridge.levels() == [(hands.TAX, 3)]


def test_a_level_the_game_changed_back_is_set_again():
    p, said, notes, bridge, world, locked = seated()
    p.step(scene(3, world, popularity=100, spare=2))
    p.step(scene(4, world, popularity=100, spare=2, tax=7))
    p.step(scene(5, world, popularity=100, spare=2, tax=5))  # somebody else set it
    assert bridge.levels() == [(hands.TAX, 7), (hands.TAX, 7)]


def test_a_level_command_the_game_did_not_take_goes_out_again_with_the_next_view():
    # the checker's finding R11 of 24.12.2026: she kept the level as asked for and never asked again
    p, said, notes, bridge, world, locked = seated(Bridge(not_taken={"spielbefehl": 1}))
    p.step(scene(3, world, popularity=100, spare=2))
    assert [o["answer"] for o in orders(notes, "tax")] == ["refused"]
    assert "Takt 3: Das Spiel hat den Befehl für die Steuer (Stufe 7) nicht angenommen." in said
    p.step(scene(4, world, popularity=100, spare=2))
    assert bridge.levels() == [(hands.TAX, 7), (hands.TAX, 7)]
    assert [o["answer"] for o in orders(notes, "tax")] == ["refused", "queued"]
    p.step(
        scene(5, world, popularity=100, spare=2)
    )  # taken now; the eye does not show it yet: not a third time
    assert len(bridge.levels()) == 2


def test_a_level_set_back_to_the_very_level_it_had_before_her_command_is_set_again():
    p, said, notes, bridge, world, locked = seated()
    p.step(scene(3, world, popularity=100, spare=2))  # level 3 shown: she asks for 7
    p.step(scene(4, world, popularity=100, spare=2, tax=7))  # the eye shows it
    p.step(scene(5, world, popularity=100, spare=2))  # level 3 again, as before her command
    assert bridge.levels() == [(hands.TAX, 7), (hands.TAX, 7)]


MONTH = run.economy.MONTH_TICKS


def taxes(bridge):
    return [level for command, level in bridge.levels() if command == hands.TAX]


def rations(bridge):
    return [level for command, level in bridge.levels() if command == hands.RATIONS]


@pytest.mark.parametrize(
    "people, housing, taxed",
    [
        (
            (10, 10),
            10,
            True,
        ),  # a month without one person more, and nobody can come: the harvest begins
        ((10, 10), 11, False),  # a house has room: people shall come as fast as they can
        ((10, 11), 11, False),  # one more than a month ago: she is still growing
    ],
)
def test_when_her_castle_has_stopped_growing_she_takes_low_taxes_without_any_other_gain(
    people, housing, taxed
):
    # ai/catalog: eco.growth_first goes from grow to harvest "when the population stops growing", and eco.tax_low_first.
    # With low taxes whenever her houses were full, the tax flipped with every new hovel (team probe 8, 24.12.2026)
    castle = {"popularity": 100, "population": people[0], "housing": housing}
    p, said, notes, bridge, world, locked = seated(first=castle)
    p.step(scene(3, world, **castle))
    assert taxes(bridge) == []  # no month of this match lies behind her: she counts as growing
    p.step(scene(MONTH + 1, world, **dict(castle, population=people[1])))
    assert taxes(bridge) == ([run.economy.LOW_TAX] if taxed else [])
    if taxed:
        assert orders(notes, "tax")[-1]["because"]["growing"] is False


def test_after_her_harvest_has_begun_her_popularity_needs_room_above_fifty_for_low_taxes():
    castle = {"popularity": 50, "population": 10, "housing": 10}
    p, said, notes, bridge, world, locked = seated(first=castle)
    p.step(scene(MONTH + 1, world, **castle))
    assert taxes(bridge) == []


def test_rations_the_game_left_at_none_are_set_back_to_normal():
    # measured 24.12.2026 (team probe 3): a computer place without a granary read rations 0 at tick 300
    p, said, notes, bridge, world, locked = seated()
    p.step(scene(3, world, rations=0))
    assert bridge.levels() == [(hands.RATIONS, 2)]
    assert said == [
        "Takt 3: stellt die Rationen von Stufe 0 auf Stufe 2. Zweck: %s. Nahrung im Lager: 0."
        % run.PURPOSE_TEXT["popularity"]
    ]
    assert [o["because"] for o in orders(notes, "rations")] == [{"food": 0, "shown": 0}]


def test_rations_above_normal_that_she_finds_when_she_comes_are_left_until_her_first_month_is_over():
    # measured 24.12.2026 (team probe 8, step 6): she came into a match the built-in player had played with double
    # rations and a tax of 8, and set both back at her first view - for a popularity of 99 the built-in player had
    castle = {"rations": 4, "food": 200, "population": 10}
    p, said, notes, bridge, world, locked = seated(first=castle)
    p.step(scene(3, world, **castle))
    assert rations(bridge) == []


def test_the_month_she_comes_into_a_match_in_settles_nothing_about_her_rations():
    # in a fresh match the start goods arrive in it: 59 units of food that looked like a harvest, and her rations
    # went up on them (team probe 9, 24.12.2026, tick 842)
    p, said, notes, bridge, world, locked = seated(first={"food": 0, "population": 10})
    p.step(scene(MONTH + 1, world, food=59, population=10))
    assert rations(bridge) == []


def in_her_second_month(**castle):
    """She has seen a whole month begin: the first view of the month after the one she came in."""
    p, said, notes, bridge, world, locked = seated(first=castle)
    p.step(scene(MONTH + 1, world, **castle))
    del bridge.sent[:], said[:]
    return p, said, notes, bridge, world


def test_at_a_months_start_she_takes_the_ration_level_that_leaves_most_gold_of_those_her_farms_feed():
    # economy.household (25.12.2026): ten people, no market - food she cannot sell costs her nothing to eat, and double
    # rations carry the highest tax. Her farms brought 30 pieces and what her people ate (1.6): every level is open
    p, said, notes, bridge, world = in_her_second_month(food=40, population=10)
    p.step(scene(MONTH + 400, world, food=60, population=10))  # the same month: nothing
    assert rations(bridge) == []
    p.step(scene(2 * MONTH + 1, world, food=70, population=10))  # 30 more than at the month's start
    assert rations(bridge) == [4]
    assert (
        "Takt %d: stellt die Rationen von Stufe 2 auf Stufe 4. Zweck: %s. Nahrung im Lager: 70. Nach ihrer Rechnung "
        "bleibt so am meisten Gold im Monat: +12 (die Steuer, die ihre Beliebtheit dann trägt, weniger die Nahrung, "
        "die ihre Leute essen)." % (2 * MONTH + 1, run.PURPOSE_TEXT["popularity"]) in said
    )
    wanted = {"food": 70, "food_change": 30, "shown": 2, "gold": 12}
    assert orders(notes, "rations")[-1]["because"] == wanted
    p.step(
        scene(2 * MONTH + 50, world, food=90, population=10, rations=4)
    )  # settled for this month
    assert rations(bridge) == [4]


@pytest.mark.parametrize(
    "food_then, food_now, people",
    [
        (40, 40, 10),  # her stock did not grow
        (40, 30, 10),
        (
            1,
            2,
            100,
        ),  # it grew, but two units do not feed a hundred people for a month at extra rations
    ],
)
def test_her_rations_stay_normal_while_her_food_does_not_grow_or_would_not_last(
    food_then, food_now, people
):
    castle = {"population": people, "housing": people + 5}
    p, said, notes, bridge, world = in_her_second_month(food=food_then, **castle)
    p.step(scene(2 * MONTH + 1, world, **dict(castle, food=food_now)))
    assert rations(bridge) == []


def test_her_rations_come_down_to_what_her_farms_feed_when_her_stock_no_longer_holds_a_month():
    # a hundred people at double rations eat 32 pieces a month; her farms brought 22 and 20 lie in her store. Normal
    # rations (16) her farms feed
    castle = {"population": 100, "housing": 110, "rations": 4}
    p, said, notes, bridge, world = in_her_second_month(food=30, **castle)
    p.step(scene(2 * MONTH + 1, world, **dict(castle, food=20)))
    assert rations(bridge) == [2]
    # a stock that shrinks but still holds a month of double rations stays as it is
    p, said, notes, bridge, world = in_her_second_month(food=900, **castle)
    p.step(scene(2 * MONTH + 1, world, **dict(castle, food=800)))
    assert rations(bridge) == []


def test_a_load_to_an_earlier_month_starts_her_books_anew():
    castle = {"population": 10, "food": 10}
    p, said, notes, bridge, world, locked = seated(first=castle)
    p.step(scene(2 * MONTH + 5, world, **castle))  # a month went by, nothing changed
    p.step(
        scene(MONTH + 5, world, **dict(castle, food=90))
    )  # the tick went back: no month has ended
    p.step(scene(MONTH + 9, world, **dict(castle, food=95)))
    assert rations(bridge) == []


MARKET = {"2:8": 1, "2:26": 1}  # a mercenary post and a market of hers
STOCKED = dict(MARKET, **{"2:19": 1})  # ... and a granary, that may stand empty
FRUIT, WOOD = run.economy.FRUIT_WARE, run.economy.WOOD_WARE


def test_she_builds_one_market_right_after_her_granary():
    p, said, notes, bridge, world, locked = seated()
    p.step(scene(3, world, wood=50, population=1, buildings={"2:19": 1}))
    assert kinds_built(bridge)[0] == "BT_MARKETPLACE"
    assert kinds_built(bridge).count("BT_MARKETPLACE") == 1
    p, said, notes, bridge, world, locked = seated()
    p.step(scene(3, world, wood=50, population=10, buildings=MARKET))
    assert "BT_MARKETPLACE" not in kinds_built(bridge)


@pytest.mark.usefixtures("archers_due")
def test_food_beyond_her_cushion_is_sold_a_lot_at_a_time_and_said_once():
    # Daniel 25.12.2026: sell what lies beyond her cushion (economy.food_kept): 30 for 100 people
    p, said, notes, bridge, world, locked = seated(
        first={"food": 35, "population": 100, "housing": 100}
    )
    p.step(scene(3, world, food=35, population=100, housing=100, buildings=MARKET))
    assert bridge.sales() == [FRUIT]
    assert said == [
        "Takt 3: verkauft ab jetzt am Markt, was sie an Äpfeln nicht braucht (Vorrat 35, sie behält 30). Zweck: %s."
        % run.PURPOSE_TEXT["gold"]
    ]
    assert orders(notes, "sell") == [
        {
            "tick": 3,
            "verb": "sell",
            "purpose": "gold",
            "ware": FRUIT,
            "number": 5,
            "because": {"stock": 35, "kept": 30, "gold": 0},
            "answer": "queued",
        }
    ]
    p.step(
        scene(4, world, food=35, population=100, housing=100, buildings=MARKET)
    )  # the lot is not off her stock yet
    assert bridge.sales() == [FRUIT]
    p.step(
        scene(5, world, food=40, population=100, housing=100, buildings=MARKET)
    )  # another stock: the next lot
    assert bridge.sales() == [FRUIT, FRUIT] and len(said) == 1
    p.step(
        scene(6, world, food=34, population=100, housing=100, buildings=MARKET)
    )  # 34 - 5 is less than she keeps
    assert bridge.sales() == [FRUIT, FRUIT]


def test_without_a_market_nothing_is_sold():
    p, said, notes, bridge, world, locked = seated(first={"food": 500, "population": 10})
    p.step(scene(3, world, food=500, wood=0, population=9, buildings=POST))
    assert bridge.sales() == []


@pytest.mark.usefixtures("archers_due")
def test_wood_is_sold_beyond_the_most_she_built_with_in_a_month_and_none_in_her_first_month():
    # team probe 9 (24.12.2026): she sold 30 of her start wood in the first 1600 ticks and then built nothing for
    # 2000 ticks, with seven idle peasants
    dearest = max(COSTS.values())
    # her opening stands, and nobody at her fire waits for a workplace: she builds nothing
    plenty = {"wood": dearest + 5, "buildings": AFTER_OPENING, "workers": STAFF}
    plenty.update(population=30, housing=42, peasants=0)
    p, said, notes, bridge, world, locked = seated(first=plenty)
    p.step(scene(3, world, **plenty))
    assert bridge.sales() == []  # no month of this match behind her
    p.step(
        scene(MONTH + 1, world, **plenty)
    )  # she built nothing in that month: her dearest building is kept
    assert bridge.sales() == [WOOD]
    assert said[-1] == (
        "Takt %d: verkauft ab jetzt am Markt, was sie an Holz nicht braucht (Vorrat %d, sie behält %d). Zweck: %s."
        % (MONTH + 1, dearest + 5, dearest, run.PURPOSE_TEXT["gold"])
    )


def test_the_wood_of_a_month_of_building_is_kept_the_month_after():
    p, said, notes, bridge, world, locked = seated()
    p.step(scene(3, world, wood=50))  # her first go: granary, market, four hovels, four huts
    built = p.wood_built
    assert built == 46 > max(COSTS.values())  # never less than her dearest building costs
    p.step(scene(4, world, wood=4, buildings=dict(TOWN, **{"2:3": 4})))
    assert p.orders == []
    quiet = {"population": 30, "housing": 42, "buildings": AFTER_OPENING, "workers": STAFF}
    enough = next(n for n in range(built, 500) if n - run.economy.lot(n) >= built)
    p.step(scene(MONTH + 1, world, wood=enough - 1, **quiet))
    # a lot less would leave less than she keeps
    assert p.wood_most == built and bridge.sales() == []
    p.step(scene(MONTH + 2, world, wood=enough, **quiet))
    assert bridge.sales() == [WOOD]


def test_the_wood_of_an_open_order_is_neither_sold_nor_counted_as_brought():
    # one hut is ordered and not shown yet: its wood still lies in her store
    stands = {"population": 30, "housing": 42, "workers": {"2:3": 9, "2:13": 7}}
    stands["buildings"] = dict(AFTER_OPENING, **{"2:3": 9})
    p, said, notes, bridge, world, locked = seated(first=stands)
    p.step(scene(3, world, wood=60, **stands))
    assert kinds_built(bridge) == ["BT_WOODCUTTERSHUT"] and p.committed() == 3
    enough = next(n for n in range(20, 500) if n - run.economy.lot(n) >= 20)
    p.step(scene(MONTH + 1, world, wood=enough + 2, **stands))
    assert bridge.sales() == []  # without the hut's three pieces it is one too few
    p.step(scene(MONTH + 2, world, wood=enough + 3, **stands))
    assert bridge.sales() == [WOOD]


def test_what_she_sold_of_her_food_counts_as_brought_when_her_rations_are_settled_and_she_names_the_months_sales():
    # else selling would keep her stock level and her farms would read as bringing nothing
    castle = {"population": 10, "buildings": MARKET}
    p, said, notes, bridge, world = in_her_second_month(food=35, **castle)
    p.step(scene(MONTH + 3, world, food=36, **castle))  # one lot sold in this month
    assert bridge.sales() == [FRUIT]
    # at the next month's start she has one unit less than at this one's: her farms brought 4 and what was eaten
    p.step(scene(2 * MONTH + 1, world, food=34, **castle))
    assert rations(bridge) == [4]
    assert orders(notes, "rations")[-1]["because"]["food_change"] == 4
    assert "Takt %d: Im letzten Monat am Markt verkauft: 5 Äpfel." % (2 * MONTH + 1) in said


def test_a_sale_without_her_stamp_stops_her_for_the_match():
    bridge = Bridge(unstamped_orders=("spielbefehl",))
    p, said, notes, bridge, world, locked = seated(bridge, first={"food": 50, "population": 10})
    p.step(scene(3, world, food=50, population=10, buildings=MARKET))
    assert p.stopped and orders(notes, "sell")[0]["answer"] == "not_stamped"
    assert said[0].startswith(
        "Takt 3: HALT. Ein Verkauf am Markt ging ohne SamurAIs Absender ins Spiel"
    )


def test_a_sale_the_game_did_not_take_is_said_once_and_tried_again():
    bridge = Bridge(not_taken={"spielbefehl": 2})
    p, said, notes, bridge, world, locked = seated(bridge, first={"food": 50, "population": 10})
    for tick in (3, 4, 5):
        p.step(scene(tick, world, food=50, population=10, buildings=MARKET))
    assert [o["answer"] for o in orders(notes, "sell")] == ["refused", "refused", "queued"]
    assert [line for line in said if "nimmt den Verkauf" in line] == [
        "Das Spiel nimmt den Verkauf von Äpfeln am Markt nicht an. Sie versucht es weiter."
    ]


def test_a_tax_command_without_her_stamp_stops_her_for_the_match():
    p, said, notes, bridge, world, locked = seated(Bridge(unstamped_orders=("spielbefehl",)))
    p.step(scene(3, world, popularity=100, spare=2, rations=0))
    assert len(bridge.levels()) == 1 and p.stopped  # the rations are not sent after that
    assert [o["answer"] for o in orders(notes)] == ["not_stamped"] and "stopped" in notes.events()
    assert said == [
        "Takt 3: HALT. Der Befehl für die Steuer ging ohne SamurAIs Absender ins Spiel und kann für einen anderen "
        "Spieler gelten. Sie sendet in diesem Gefecht nichts mehr."
    ]
    p.step(scene(4, world, popularity=100, spare=2, rations=0))
    assert len(bridge.levels()) == 1


def test_without_a_post_or_without_gold_to_spare_she_recruits_nobody():
    p, said, notes, bridge, world, locked = seated()
    p.step(scene(3, world, monks(1), gold=2000, peasants=6))
    p.step(scene(4, world, gold=run.army.GOLD_RESERVE + 10, peasants=6, buildings=POST))
    assert bridge.recruits() == []


@pytest.mark.usefixtures("archers_due")
def test_she_reads_from_her_gold_what_the_game_took_of_an_order_and_counts_those_recruits_as_there():
    # a recruit walks to the post first and counts as a peasant until he is there (measured 24.12.2026, team probes 3
    # and 4); the game takes his gold in the tick of the command
    p, said, notes, bridge, world, locked = seated()
    wave, guard, price = run.army.WAVE, ARCHERS_HOME, run.army.PRICE[ARCHER]
    p.step(scene(3, world, gold=2000, peasants=10, buildings=POST))
    assert bridge.recruits() == [ARCHER] * wave
    assert said == [
        "Takt 3: wirbt %d arabische Bogenschützen an. Zweck: Abwehr gegen Platz 1 (sein Heer auf dem Weg zu ihr oder seine Brandstifter an ihren Gebäuden) (es fehlen %d von %d). Gold 2000, "
        "freie Bauern 10." % (wave, guard, guard)
    ]
    # her next view: the gold is gone, five peasants have left the fire. She does not wait for them to arrive: the
    # rest of the guard is asked for at once, as far as her peasants go
    paid = 2000 - wave * price
    p.step(scene(4, world, recruits(wave), gold=paid, peasants=10, buildings=POST))
    assert notes.of("outcome") == [
        {"tick": 4, "order_tick": 3, "unit_type": ARCHER, "number": wave, "result": "recruited"}
    ]
    assert bridge.recruits() == [ARCHER] * guard
    because = {"have": 0, "size": guard, "against": 1}
    assert [o["because"] for o in orders(notes, "recruit")] == [
        dict(because, gold=2000, idle_peasants=10, coming=0, missing=guard),
        dict(because, gold=paid, idle_peasants=5, coming=wave, missing=guard - wave),
    ]
    assert [o["purpose"] for o in orders(notes, "recruit")] == ["defence", "defence"]
    # all eight on their way: the guard counts as full, and the two peasants left at the fire stay there
    rest = paid - (guard - wave) * price
    p.step(scene(5, world, recruits(guard), gold=rest, peasants=10, buildings=POST))
    p.step(scene(6, world, archers(guard), gold=rest, peasants=2, buildings=POST))
    assert bridge.recruits() == [ARCHER] * guard
    assert not [line for line in said if "keinen" in line]


@pytest.mark.usefixtures("archers_due")
def test_peasants_with_a_workplace_waiting_for_them_are_not_free():
    p, said, notes, bridge, world, locked = seated()
    # ten peasants at the fire; two huts wait for their woodcutters: eight are free
    p.step(scene(3, world, gold=2000, peasants=10, buildings=dict(POST, **{"2:3": 2})))
    assert len(bridge.recruits()) == run.army.WAVE
    assert orders(notes, "recruit")[0]["because"]["idle_peasants"] == 8
    p, said, notes, bridge, world, locked = seated()
    p.step(scene(3, world, gold=2000, peasants=4, buildings=dict(POST, **{"2:3": 2})))
    # four at the fire, two of them are waited for: the other two go to the post
    assert bridge.recruits() == [ARCHER] * 2


@pytest.mark.usefixtures("archers_due")
def test_an_order_the_game_took_nobody_of_is_said_and_not_given_again_until_something_changes():
    p, said, notes, bridge, world, locked = seated()
    wave = run.army.WAVE
    p.step(scene(3, world, gold=2000, peasants=10, buildings=POST))
    p.step(
        scene(4, world, gold=2000, peasants=10, buildings=POST)
    )  # no gold gone, nobody gone from the fire
    # that is no proof yet (the second checker's P13): gold that came in hides the price, a peasant who came hides
    # the one who left. She says it when no archer has shown after the time a recruit takes to show
    assert notes.of("outcome") == [] and not [line for line in said if "keinen" in line]
    p.step(scene(5, world, gold=2000, peasants=10, buildings=POST))
    assert (
        len(bridge.recruits()) == wave
    )  # the same peasants, the same archers: she does not ask again
    late = 3 + run.RECRUIT_SHOWN_WITHIN + 1
    p.step(scene(late, world, gold=2000, peasants=10, buildings=POST))
    assert notes.of("outcome")[-1] == {
        "tick": late,
        "order_tick": 3,
        "unit_type": ARCHER,
        "number": 0,
        "result": "not_recruited",
    }
    assert (
        "Takt %d: Von %d arabische Bogenschützen hat das Spiel keinen angeworben." % (late, wave)
    ) in said
    assert len(bridge.recruits()) == wave
    p.step(scene(late + 1, world, gold=2000, peasants=11, buildings=POST))
    assert len(bridge.recruits()) == 2 * wave


@pytest.mark.usefixtures("archers_due")
def test_recruits_her_gold_and_her_fire_did_not_show_count_when_the_eye_shows_them():
    # team probe 10 (24.12.2026), place 2: 47 swordsmen recruited by her record, 51 in the lists - income of the
    # same moment had hidden the price, and a new peasant the one who left
    p, said, notes, bridge, world, locked = seated()
    p.step(scene(3, world, gold=2000, peasants=10, buildings=POST))
    p.step(
        scene(4, world, gold=2000, peasants=10, buildings=POST)
    )  # nothing to be seen of the order
    p.step(
        scene(40, world, archers(2), gold=2000, peasants=10, buildings=POST)
    )  # two archers stand there
    assert notes.of("outcome")[0] == {
        "tick": 40,
        "order_tick": 3,
        "unit_type": ARCHER,
        "number": 2,
        "result": "recruited",
    }
    assert not [line for line in said if "keinen" in line]
    assert len(bridge.recruits()) > run.army.WAVE  # and she asks for the next ones


@pytest.mark.usefixtures("archers_due")
@pytest.mark.parametrize(
    "gold_gone, left_the_fire, taken",
    [
        (5 * 75, 0, 5),  # the gold alone: as many peasants came to the fire as left it
        (
            5 * 75 - 40,
            0,
            4,
        ),  # her start goods trickled in meanwhile (team probe 3): the gold says one less
        (5 * 75 - 40, 5, 5),  # - but five have left the fire
        (2 * 75, 2, 2),  # the game took two of five
        (
            1000,
            9,
            5,
        ),  # she paid for something else too, and peasants went to work: never more than she asked for
        (-30, 0, 0),  # more gold than before, nobody gone
    ],
)
def test_what_the_game_took_is_what_her_gold_or_the_peasants_gone_from_the_fire_say_whichever_is_more(
    gold_gone, left_the_fire, taken
):
    p, said, notes, bridge, world, locked = seated()
    p.step(scene(3, world, gold=2000, peasants=10, buildings=POST))
    p.step(scene(4, world, gold=2000 - gold_gone, peasants=10 - left_the_fire, buildings=POST))
    if not taken:  # neither says anything: the eye will tell (settle)
        assert notes.of("outcome") == []
        return
    assert notes.of("outcome")[0] == {
        "tick": 4,
        "order_tick": 3,
        "unit_type": ARCHER,
        "number": taken,
        "result": "recruited",
    }


@pytest.mark.usefixtures("archers_due")
def test_the_view_of_the_order_itself_tells_nothing_about_it():
    p, said, notes, bridge, world, locked = seated()
    p.step(scene(3, world, gold=2000, peasants=10, buildings=POST))
    p.step(
        scene(3, world, gold=2000, peasants=10, buildings=POST)
    )  # the eye wrote the same tick again
    assert notes.of("outcome") == [] and len(bridge.recruits()) == run.army.WAVE


@pytest.mark.usefixtures("archers_due")
@pytest.mark.parametrize(
    "shown, on_their_way, next_ones",
    [
        (8, 0, []),  # all eight came: the guard is full
        # one never arrived and nobody is on his way any more: he is asked for again
        (7, 0, [ARCHER]),
        (7, 1, []),  # one is still walking: he counts
    ],
)
def test_a_recruit_who_never_arrives_drops_out_of_her_count(shown, on_their_way, next_ones):
    # the checker's finding R3 of 24.12.2026: with her first way of counting, a recruit killed on his way kept her
    # waiting for him to the end of the match
    p, said, notes, bridge, world, locked = seated()
    wave, guard, price = run.army.WAVE, ARCHERS_HOME, run.army.PRICE[ARCHER]
    p.step(scene(3, world, gold=4000, peasants=10, buildings=POST))
    paid = 4000 - wave * price
    p.step(scene(4, world, recruits(wave), gold=paid, peasants=10, buildings=POST))
    rest = paid - (guard - wave) * price
    p.step(scene(5, world, recruits(guard), gold=rest, peasants=guard, buildings=POST))
    assert len(bridge.recruits()) == guard
    # three peasants at the fire now
    there = archers(shown) + recruits(on_their_way)
    p.step(scene(6, world, there, gold=rest, peasants=3 + on_their_way, buildings=POST))
    assert bridge.recruits()[guard:] == next_ones


@pytest.mark.usefixtures("archers_due")
def test_a_soldier_who_falls_while_a_recruit_arrives_does_not_hide_the_recruits_still_walking():
    # the eye shows three archers before and after: one fell, one came. Of her five recruits four are still away
    p, said, notes, bridge, world, locked = seated()
    wave, price = run.army.WAVE, run.army.PRICE[ARCHER]
    p.step(scene(3, world, archers(3), gold=2000, peasants=7, buildings=POST))
    paid = 2000 - wave * price
    p.step(scene(4, world, archers(3) + recruits(wave), gold=paid, peasants=7, buildings=POST))
    assert (
        len(bridge.recruits()) == wave
    )  # eight with the ones coming; two peasants stay at the fire
    p.step(scene(5, world, archers(3) + recruits(4), gold=paid, peasants=7, buildings=POST))
    assert bridge.recruits() == [ARCHER] * (
        wave + 1
    )  # 3 + 4 = 7: one archer more, from the three at the fire


def test_without_the_list_of_units_she_recruits_nobody():
    p, said, notes, bridge, world, locked = seated()
    world.broken = True
    with pytest.raises(ValueError):
        p.step(scene(3, world, gold=2000, peasants=10, buildings=POST))
    assert bridge.recruits() == []


@pytest.mark.usefixtures("archers_due")
def test_a_recruit_command_without_her_stamp_stops_her_for_the_match():
    p, said, notes, bridge, world, locked = seated(Bridge(unstamped_orders=("werbe",)))
    p.step(scene(3, world, gold=2000, peasants=10, buildings=POST))
    assert p.stopped and orders(notes, "recruit")[0]["answer"] == "not_stamped"
    assert said[0].startswith(
        "Takt 3: HALT. Der Befehl zum Anwerben ging ohne SamurAIs Absender ins Spiel"
    )


def test_without_fighters_and_without_a_snapshot_due_she_does_not_ask_for_the_list_of_units():
    p, said, notes, bridge, world, locked = seated()
    p.step(scene(3, world))
    assert not [c for c in bridge.sent if "lagebild" in c] and locked == []


def test_her_fighters_get_their_guard_orders_once_and_the_lord_lock_is_told_the_units_first():
    p, said, notes, bridge, world, locked = seated()
    host = monks(3) + [
        (60, 2, ARCHER, HOME[0], HOME[1] + 2),
        (7, 2, LORD, *HOME),
        (5, 1, LORD, *OTHER),
    ]
    p.step(scene(3, world, host))
    front = run.army.beside(HOME)
    assert bridge.walks() == [
        ([30, 31, 32], front),
        ([60], HOME),
    ]  # the melee before the keep, the shooter at it
    assert locked == [(3, len(host), 2)]
    assert said == ["Takt 3: Ihre Kämpfer stehen Wache am Bergfried (3 Nahkämpfer, 1 Schützen)."]
    guard = orders(notes, "guard")
    assert [(o["units"], o["around"], o["to"], o["answer"], o["mode"]) for o in guard] == [
        ([30, 31, 32], list(front), list(front), "queued", "guard"),
        ([60], list(HOME), list(HOME), "queued", "guard"),
    ]
    assert [g["because"]["reason"] for g in guard] == ["guard_home", "guard_home"]
    p.step(scene(4, world, host))
    assert len(bridge.walks()) == 2 and len(said) == 1  # an order is given once


def test_a_tile_the_game_does_not_take_is_replaced_by_the_nearest_one_it_takes():
    # the camp fire in front of a keep is no destination (measured 24.12.2026, team probe 3)
    front = run.army.beside(HOME)
    p, said, notes, bridge, world, locked = seated(Bridge(no_way={front}))
    p.step(scene(3, world, monks(2)))
    units, spot = bridge.walks()[0]
    assert spot != front and hands.distance(spot, front) == 1
    assert orders(notes, "guard")[0]["to"] == list(spot)
    # her council knows it: by where they walk it sees whether they have heard the order (army.py, _lost)
    assert [p.council.told[nr][1] for nr in units] == [spot] * 2


def test_where_the_game_takes_no_tile_at_all_nothing_is_sent_and_she_says_so_once():
    front = run.army.beside(HOME)
    p, said, notes, bridge, world, locked = seated(
        Bridge(no_way=set(hands.rings(front, hands.WIDE)))
    )
    p.step(scene(3, world, monks(2)))
    p.step(scene(4, world, monks(2)))
    assert bridge.walks() == [] and orders(notes, "guard")[0]["answer"] == "no_way"
    assert orders(notes, "guard")[0]["to"] is None
    refused = [line for line in said if "kein Feld als Ziel" in line]
    assert refused == [
        "Takt 3: Das Spiel nimmt bei (%d,%d) kein Feld als Ziel an. Die Einheiten bleiben, wo sie sind."
        % front
    ]


def test_an_order_the_game_took_no_tile_for_is_asked_again_only_when_something_has_changed():
    # the checker's finding R7 of 24.12.2026: her council held such an order as given, and it never came again
    front = run.army.beside(HOME)
    p, said, notes, bridge, world, locked = seated(
        Bridge(no_way=set(hands.rings(front, hands.WIDE)))
    )
    p.step(scene(3, world, monks(2)))
    asked = len([c for c in bridge.sent if "wegtest" in c])
    p.step(
        scene(4, world, monks(2))
    )  # the same units at the same tiles: the game would answer the same
    assert len([c for c in bridge.sent if "wegtest" in c]) == asked
    assert len(orders(notes, "guard")) == 1
    bridge.no_way.clear()  # the way is free now
    moved = [(30, 2, MONK, HOME[0] + 5, HOME[1]), (31, 2, MONK, HOME[0] + 1, HOME[1])]
    p.step(scene(5, world, moved))  # the first of them stands elsewhere: she asks again
    assert [units for units, spot in bridge.walks()] == [[30, 31]]
    assert [o["answer"] for o in orders(notes, "guard")] == ["no_way", "queued"]
    # and the first ones once more, as they stood: there has been a way since
    p.council.forget([30, 31])
    p.step(scene(6, world, monks(2)))
    assert [o["answer"] for o in orders(notes, "guard")] == ["no_way", "queued", "queued"]


def test_a_warning_that_comes_with_a_later_answer_stops_her_too():
    # the bridge stamps an order for units only when it works its queue off, a tick or more after it answered the
    # command: its warning then stands in the answer to whatever is asked next (the checker's finding R8, 24.12.2026)
    p, said, notes, bridge, world, locked = seated(Bridge(late_warning=("lagebild",)))
    p.step(scene(3, world, monks(2), spare=2))
    assert p.stopped and "stopped" in notes.events()
    assert bridge.walks() == [] and bridge.levels() == []
    assert said == [
        "Takt 3: HALT. Ein Befehl ging ohne SamurAIs Absender ins Spiel und kann für einen anderen Spieler gelten. "
        "Sie sendet in diesem Gefecht nichts mehr."
    ]
    sent = len(bridge.sent)
    p.step(scene(4, world, monks(2), spare=2))
    assert len(bridge.sent) == sent


def test_her_council_is_told_where_an_attack_order_stands_in_the_bridges_queue():
    p, said, notes, bridge, world, locked = seated()
    host = monks(3)
    p.step(scene(3, world, host))
    bridge.queue = 4
    p.step(scene(4, world, host + [(700, 1, SPEARMAN, HOME[0] + 6, HOME[1])]))
    assert p.council.struck == {700: (4, 4)}  # ordered at tick 4, fourth in the bridge's queue


def test_enemy_fighters_at_her_keep_are_attacked_by_her_melee_units_and_she_says_so():
    p, said, notes, bridge, world, locked = seated()
    host = monks(3)
    p.step(scene(3, world, host))
    raider = (700, 1, SPEARMAN, HOME[0] + 6, HOME[1])
    p.step(scene(4, world, host + [raider]))
    assert bridge.attacks() == [([32], 700)]
    assert said[-1] == "Takt 4: Feinde an ihrem Bergfried (1). 1 von 3 Nahkämpfern greifen sie an."
    attack = orders(notes, "attack")[0]
    assert (attack["target"], attack["mode"], attack["because"]["reason"]) == (
        700,
        "defend",
        "threat_at_home",
    )
    p.step(scene(5, world, host))  # the raider is gone
    # only the one who went comes back: the other two never left
    assert bridge.walks()[-1] == ([32], run.army.beside(HOME))
    assert said[-1] == "Takt 5: Ihre Kämpfer stehen Wache am Bergfried (3 Nahkämpfer, 0 Schützen)."


def test_a_unit_of_her_own_team_at_her_keep_is_no_enemy():
    p, said, notes, bridge, world, locked = seated()
    host = monks(3)
    p.step(scene(3, world, host, teams=(1, 1)))
    p.step(scene(4, world, host + [(700, 1, SPEARMAN, HOME[0] + 6, HOME[1])], teams=(1, 1)))
    assert bridge.attacks() == []


def test_a_place_left_aside_is_nobody_to_her():
    """Its human only looks on (--aside): nobody goes at his castle, nor at a soldier of his beside her keep."""
    p, said, notes, bridge, world, locked = seated(aside=(1,))
    host = monks(3)
    p.step(scene(3, world, host))
    p.step(scene(4, world, host + [(700, 1, SPEARMAN, HOME[0] + 6, HOME[1])]))
    assert bridge.attacks() == [] and list(p.standing(view(5))) == [2]


def test_an_ally_with_enemies_at_his_keep_gets_as_many_of_her_melee_units_as_he_is_short_of():
    world, bridge, said, notes = World(), Bridge(keeps=FOUR_KEEPS), [], Notes()
    p = run.Player(bridge, TABLE, world, said.append, slot=2, journal=notes)
    for tick in (1, 2):
        p.step(team_view(tick, entries=(1, 1)))
    host = monks(4, FOUR_KEEPS[2])
    p.step(team_scene(3, world, host))
    ally = FOUR_KEEPS[1]
    raider = (700, 4, SPEARMAN, ally[0] + 5, ally[1])
    p.step(team_scene(4, world, host + [raider]))
    assert bridge.walks()[-1] == ([30], run.army.beside(ally))
    assert said[-1] == (
        "Takt 4: Am Bergfried von Platz 1 stehen 1 Feinde und 0 eigene Kämpfer. Sie schickt 1 von 4 "
        "Nahkämpfern zu Hilfe."
    )
    assert orders(notes, "move")[0]["because"]["reason"] == "ally_threatened"


def test_an_order_the_bridge_did_not_answer_comes_again_with_the_next_view():
    p, said, notes, bridge, world, locked = seated(Bridge(silent={"angriff": 1}))
    with pytest.raises(hands.NoAnswer):
        p.step(scene(3, world, monks(2)))
    assert bridge.walks() != [] and orders(notes) == []  # sent, but not known to have gone in
    p.step(scene(4, world, monks(2)))
    assert [o["units"] for o in orders(notes, "guard")] == [[30, 31]]


def test_when_the_list_of_units_cannot_be_had_she_still_builds_and_her_fighters_keep_their_orders():
    p, said, notes, bridge, world, locked = seated()
    world.broken = True
    with pytest.raises(ValueError):  # said like any other trouble of a view, after she has played
        p.step(scene(3, world, monks(2), wood=5))
    assert len(bridge.builds()) == 1 and bridge.walks() == [] and locked == []
    assert notes.of("snapshot") == []


def test_an_attack_the_lord_lock_took_out_is_written_down_as_refused():
    barred = "LORDSPERRE: Angriff auf den gegnerischen Lord 700 allein mit unserem Lord verworfen (Tick 4)"

    class Locked(Bridge):
        def answer(self, c):
            return [barred] if "ziel" in c.get("angriff", {}) else Bridge.answer(self, c)

    p, said, notes, bridge, world, locked = seated(Locked())
    host = monks(3)
    p.step(scene(3, world, host))
    p.step(scene(4, world, host + [(700, 1, SPEARMAN, HOME[0] + 6, HOME[1])]))
    assert orders(notes, "attack")[0]["answer"] == "refused"
    assert (
        said[-1]
        == "Takt 4: Die Lord-Sperre des Befehlskanals hat den Angriff auf Einheit 700 verworfen."
    )


def test_coming_into_a_match_again_her_council_starts_anew_and_gives_the_orders_again():
    # a load puts her fighters back where the save had them: what she told them before does not stand any more
    p, said, notes, bridge, world, locked = seated()
    host = monks(2)
    p.step(scene(3, world, host))
    assert len(bridge.walks()) == 1
    p.step(scene(2, world, host))  # an earlier tick: the match was loaded
    p.step(scene(3, world, host))
    p.step(scene(4, world, host))
    assert len(bridge.walks()) == 2


def test_she_plays_a_place_named_with_also_beside_the_ones_that_show_samurai():
    bridge = Bridge(keeps=FOUR_KEEPS)
    said, notes = [], {}

    def make(place, how, speak):
        notes[place] = (how, Notes())
        return run.Player(
            bridge, TABLE, World(), speak, slot=place, how=how, journal=notes[place][1]
        )

    table = run.Seats(make, said.append, None, [1])
    table.step(team_view(1))
    assert sorted(table.players) == [1, 2, 3]
    assert {place: how for place, (how, _) in notes.items() if place} == {
        1: "told",
        2: "shown",
        3: "shown",
    }
    table.step(team_view(2, entries=(1, 1)))
    assert (
        table.players[1].sat and hands.HUMAN_ENTRY + 4 not in bridge.pokes()
    )  # a human's place needs no write


def test_a_place_that_gives_up_goes_out_of_the_order_for_the_eye_and_her_other_places_stay(
    tmp_path, monkeypatch
):
    # the second checker's P16: the order "every place of her kind" held the place that gave up too
    path = tmp_path / run.SEATS
    number = os.open(str(path), os.O_RDWR | os.O_CREAT | getattr(os, "O_BINARY", 0))
    os.write(number, b"*:17 1:* 4:*")
    held = [number]
    run.drop_seat(held, str(tmp_path), [3, 1])
    assert path.read_bytes() == b"1:* 3:*" and held == [number]
    ended = []
    monkeypatch.setattr(run, "release_seats", lambda held, bridge: ended.append(list(held)))
    run.drop_seat(held, str(tmp_path), [])  # her last place: the order ends
    assert ended == [[number]]
    os.close(number)


def test_the_order_for_the_eye_names_her_kind_and_the_places_she_plays_as_well():
    assert run.seat_order(None) == "*:%d" % run.HER_COMPUTER
    assert run.seat_order(None, [1, 4]) == "*:%d 1:* 4:*" % run.HER_COMPUTER
    assert run.seat_order(3, [1]) == "3:*"


# --- where she builds (Daniel 24.12.2026: "nahe am kornspeicher maximale apfelerzeugnisse, holzfäller an bäumen,
# gebäude sollten sich niemals unnötig den eingang versperren") ---

GRANARY, FARM, HUT = (TABLE[name] for name in ("BT_GRANARY", "BT_APPLEFARM", "BT_WOODCUTTERSHUT"))


def searched(bridge, building):
    """The centres of her place searches for one building."""
    return [(s["x"], s["y"]) for s in bridge.searches() if s["mapper"] == building["mapper"]]


def test_an_apple_farm_is_looked_for_around_her_granary_and_not_around_her_keep():
    p, said, notes, bridge, world, locked = seated()
    store = (HOME[0] + 30, HOME[1] - 20)
    world.buildings = [(9, 2, GRANARY["laufzeit"], store[0], store[1], store[0] - 1, store[1] + 3)]
    have = dict(TOWN, **{"2:3": 10})  # what her opening lacks now are its farms
    p.step(scene(3, world, monks(1), wood=5, buildings=have))
    assert searched(bridge, FARM) == [store]
    assert [b["mapper"] for b in bridge.builds()] == [FARM["mapper"]]


def test_of_two_granaries_the_one_nearer_to_her_keep_counts():
    p, said, notes, bridge, world, locked = seated()
    near, far = (HOME[0] + 10, HOME[1]), (HOME[0] + 60, HOME[1])
    world.buildings = [(9, 2, 19, far[0], far[1], 0, 0), (8, 2, 19, near[0], near[1], 0, 0)]
    world.buildings.append(
        (7, 1, 19, HOME[0] + 1, HOME[1], 0, 0)
    )  # somebody else's granary is no place for her farms
    p.step(scene(3, world, monks(1), wood=50, peasants=4, buildings={"2:3": 1, "2:19": 2}))
    assert searched(bridge, FARM) == [near]


def test_the_granary_is_looked_for_next_to_where_an_apple_farm_can_stand():
    p, said, notes, bridge, world, locked = seated()
    p.step(scene(3, world, monks(1), wood=50, buildings={"2:3": 1}))
    farmland = (HOME[0] + 1, HOME[1])  # the stand-in's first free place east of a search's centre
    assert searched(bridge, FARM) == [HOME] and searched(bridge, GRANARY) == [farmland]


def test_where_no_farm_can_stand_the_granary_goes_to_her_keep():
    p, said, notes, bridge, world, locked = seated(Bridge(free={FARM["mapper"]: 0}))
    p.step(scene(3, world, monks(1), wood=50, buildings={"2:3": 1}))
    assert searched(bridge, GRANARY) == [HOME]


WOOD_PAYS = {
    2: 5.0,
    13: 12.8,
}  # by the ware of the chain (wood, apples): a woodcutter brings five pieces a month -
# at the four gold a piece she pays for wood that is more than a farmer brings


def at_its_door(tree):
    """The corner of a hut that opens onto this tree: there her search for its place begins."""
    return tuple(tree[axis] - run.layout.HUT_DOOR[axis] for axis in (0, 1))


def test_a_hut_is_not_looked_for_in_the_wood_at_her_granary():
    p, said, notes, bridge, world, locked = seated(known=WOOD_PAYS)
    store = (HOME[0] + 30, HOME[1])
    world.buildings = [(9, 2, GRANARY["laufzeit"], store[0], store[1], 0, 0)]
    palms = [(store[0] + 2 + i % 5, store[1] + i // 5) for i in range(20)]
    wood = [(HOME[0] - 50 + i % 5, HOME[1] + i // 5) for i in range(20)]
    rows = ["%d 2 2 %d %d 3 9 9 3" % (number, x, y) for number, (x, y) in enumerate(palms + wood)]
    world.trees = "nr art zustand x y stufe rest voll groesse\n" + "\n".join(rows) + "\n"
    # one peasant is free and the farm she wants costs more wood than she has: a woodcutter comes first
    # - what he saves her at her market is more than a farmer brings
    stands = dict(MARKET, **{"2:19": 1, "2:3": 1, "2:32": 1})
    workers = {"2:3": 1, "2:13": 1}
    fed = {"food": 200}  # she is not hungry: food for the hungry is not put off for a hut
    p.step(scene(3, world, monks(1), wood=4, peasants=1, buildings=stands, workers=workers, **fed))
    assert searched(bridge, HUT) == [
        at_its_door(min(wood, key=lambda tree: hands.distance(tree, HOME)))
    ]


def test_for_every_hut_she_reads_the_trees_anew_and_goes_to_the_nearest_tree_with_room():
    # trees get felled: nine huts stood in one block where none was left (measured 24.12.2026, team probe 4). And a
    # tree has room for three huts (Daniel 06.10.2026)
    p, said, notes, bridge, world, locked = seated()
    lone = (HOME[0] + 3, HOME[1])
    wood = [(HOME[0] + 40 + i % 5, HOME[1] + i // 5) for i in range(20)]
    rows = ["%d 2 2 %d %d 3 9 9 3" % (number, x, y) for number, (x, y) in enumerate([lone] + wood)]
    world.trees = "nr art zustand x y stufe rest voll groesse\n" + "\n".join(rows) + "\n"
    asked = len([c for c in bridge.sent if "rohstoffkarte" in c])
    p.step(scene(3, world, monks(1), wood=3, buildings=TOWN))
    assert len([c for c in bridge.sent if "rohstoffkarte" in c]) == asked + 1
    assert searched(bridge, HUT) == [at_its_door(lone)]
    # three huts stand at that tree: the next one goes to the wood
    p, said, notes, bridge, world, locked = seated()
    world.trees = "nr art zustand x y stufe rest voll groesse\n" + "\n".join(rows) + "\n"
    world.buildings = [
        (20 + i, 2, HUT["laufzeit"], lone[0] + i, lone[1] + 2, 0, 0) for i in range(3)
    ]
    p.step(
        scene(
            3,
            world,
            monks(1),
            wood=3,
            buildings=dict(TOWN, **{"2:3": 3}),
            workers={"2:3": 3},
        )
    )
    # the nearest tree first; as long as a hut at the next one could bring more than its best place there, that one too
    nearest = min(wood, key=lambda tree: hands.distance(tree, HOME))
    asked = searched(bridge, HUT)
    assert asked[0] == at_its_door(nearest) and at_its_door(lone) not in asked
    assert len(asked) <= run.SEARCHES


def test_a_place_that_would_cover_the_tile_in_front_of_a_door_is_passed_over():
    p, said, notes, bridge, world, locked = seated()
    # the stand-in offers places in a row east of the search's centre; the door of a building stands in that row
    tree = (100, 100)  # the nearer of the two trees of the stand-in: the hut's search starts there
    door = (tree[0] + 1, tree[1] - 2)
    world.buildings = [(9, 1, 1, door[0], door[1] - 5, door[0], door[1])]
    p.step(scene(3, world, monks(1), wood=3, buildings=TOWN))
    built = bridge.builds()[0]
    size = HUT["b"]
    assert built["mapper"] == HUT["mapper"]
    assert not (
        built["x"] - 1 <= door[0] < built["x"] + size + 1
    )  # the door and the tiles next to it stay free
    assert built["x"] == door[0] + 2  # and it is the nearest place that does so


TREE_HEAD = "nr art zustand x y stufe rest voll groesse"
FARM_AT, SECOND_FARM = (160, 100), (180, 100)


def orchard_rows(corner, grown, first=500):
    """The rows of the eight apple trees of a farm in the bridge's tree list, all in one stage."""
    spots = [(dx, dy) for dx in (1, 5, 9) for dy in (1, 5, 9) if (dx, dy) != (1, 1)]
    return [
        "%d 15 2 %d %d %d 0 0 3" % (first + i, corner[0] + dx, corner[1] + dy, grown)
        for i, (dx, dy) in enumerate(spots)
    ]


def farming(world, stages, wood=5):
    """A view in which her brain asks for an apple farm: all of her opening stands but its farms, a peasant is free,
    and she has the wood for one - with one farm standing for every stage of `stages`, the oldest first. A monk of
    hers makes her ask for the lists."""
    spots = [(FARM_AT[0] + 20 * i, FARM_AT[1]) for i in range(len(stages))]
    farm = TABLE["BT_APPLEFARM"]["laufzeit"]
    world.buildings = [(40 + i, 2, farm, x, y, 0, 0) for i, (x, y) in enumerate(spots)]
    rows = ["1 2 2 300 200 3 9 9 3"]
    for i, (spot, grown) in enumerate(zip(spots, stages, strict=True)):
        rows += orchard_rows(spot, grown, 500 + 10 * i)
    world.trees = TREE_HEAD + "\n" + "\n".join(rows) + "\n"
    stands = dict(AFTER_OPENING, **{"2:%d" % farm: len(stages)})
    workers = dict(STAFF, **{"2:13": len(stages)})
    # food in her store: she is not hungry, so what comes after a farm that is held back is not more food
    return {
        "wood": wood,
        "peasants": 1,
        "buildings": stands,
        "workers": workers,
        "food": 50,
        "population": 30,
        "housing": 42,
    }


def kinds_built(bridge):
    names = {building["mapper"]: name for name, building in TABLE.items()}
    return [names[b["mapper"]] for b in bridge.builds()]


def test_her_first_apple_farm_is_planted_at_once_and_begins_her_first_group():
    p, said, notes, bridge, world, locked = seated()
    p.step(scene(3, world, monks(1), **farming(world, [])))
    assert kinds_built(bridge) == ["BT_APPLEFARM"]
    assert p.group_first == (bridge.builds()[0]["x"], bridge.builds()[0]["y"])


def test_while_the_trees_of_her_group_are_young_more_farms_join_it():
    p, said, notes, bridge, world, locked = seated()
    p.step(scene(3, world, monks(1), **farming(world, [0])))
    assert kinds_built(bridge) == ["BT_APPLEFARM"]
    assert p.group_first is None  # the group is the one that stands; nothing new began
    assert not [line for line in said if "Apfelplantagen" in line]


@pytest.mark.parametrize("ripening", [1, 2, 4, 5])
def test_while_the_trees_of_her_group_are_not_ripe_she_plants_no_farm_and_builds_what_comes_next(
    ripening,
):
    # ai/catalog/tactics.json eco.seasoning; Daniel 24.12.2026: "keine geseasonten farmen"
    p, said, notes, bridge, world, locked = seated()
    p.step(scene(3, world, monks(1), **farming(world, [ripening])))
    assert kinds_built(bridge) == ["BT_WOODCUTTERSHUT"]
    assert said[1] == (  # her guard speaks first
        "Takt 3: wartet mit neuen Apfelplantagen, bis die Bäume ihrer letzten Gruppe reif sind (Stufe %d, reif "
        "ist Stufe 3)." % ripening
    )


def test_when_the_trees_of_her_group_are_ripe_the_next_group_begins():
    p, said, notes, bridge, world, locked = seated()
    p.step(scene(3, world, monks(1), **farming(world, [3])))
    assert kinds_built(bridge) == ["BT_APPLEFARM"]
    assert said[1] == (  # her guard speaks first
        "Takt 3: Die Bäume ihrer letzten Gruppe sind reif. Sie pflanzt die nächste Gruppe Apfelplantagen."
    )
    assert p.group_first == (bridge.builds()[0]["x"], bridge.builds()[0]["y"])


def test_when_the_first_farm_of_her_group_is_gone_her_newest_farm_speaks_for_the_group():
    # the second checker's P12: a first farm that was lost read as "ordered and not built yet" for good, and no farm
    # was held back any more
    p, said, notes, bridge, world, locked = seated()
    p.group_first = (999, 999)  # the farm she began her group with does not stand any more
    p.step(scene(3, world, monks(1), **farming(world, [1])))  # her newest farm is ripening
    assert kinds_built(bridge) == ["BT_WOODCUTTERSHUT"] and p.group_first is None


def test_without_knowing_her_groups_she_goes_by_her_newest_farm():
    # she came into a match that was under way: the older farm is ripe, the newer one is ripening
    p, said, notes, bridge, world, locked = seated()
    p.step(scene(3, world, monks(1), **farming(world, [3, 1])))
    assert kinds_built(bridge) == ["BT_WOODCUTTERSHUT"]
    p, said, notes, bridge, world, locked = seated()
    p.step(scene(3, world, monks(1), **farming(world, [1, 3])))
    assert kinds_built(bridge) == ["BT_APPLEFARM"]


def test_the_group_she_began_is_judged_by_its_first_farm_not_by_its_newest():
    # the first farm of her group still stands in stage 0 while a later one of the same group is found ripening:
    # more farms may join (a group is open for as long as its first farm is young)
    p, said, notes, bridge, world, locked = seated()
    p.group_first = FARM_AT
    p.step(scene(3, world, monks(1), **farming(world, [0, 1])))
    assert kinds_built(bridge) == ["BT_APPLEFARM"]


def test_her_first_group_takes_half_of_the_farms_of_her_opening_and_she_says_when_the_others_come():
    """Daniel's match of 29.12.2026: the seven farms of her opening were planted in one go at tick 105, so all of them bore
    together and stood bare together. The ten-farm plans of the apple runs on the green map: the half nearest to the granary at
    once, the others when the trees of those are ripe."""
    p, said, notes, bridge, world, locked = seated()
    half = run.growth.FIRST_GROUP
    p.step(scene(3, world, monks(1), **farming(world, [], wood=40)))
    assert (
        kinds_built(bridge)[:half] == ["BT_APPLEFARM"] * half
        and kinds_built(bridge).count("BT_APPLEFARM") == half
    )
    assert (
        p.farms_owed
        and len([line for line in said if "übrigen Apfelplantagen ihrer Eröffnung" in line]) == 1
    )


@pytest.mark.parametrize(("young", "planted"), [(2, 2), (3, 1), (4, 0)])
def test_while_her_only_group_is_young_it_takes_no_farm_beyond_that_half(young, planted):
    # read from the trees of her farms, not from her notes: it holds after a saved match is loaded, too
    assert run.growth.FIRST_GROUP == 4
    p, said, notes, bridge, world, locked = seated()
    p.step(scene(3, world, monks(1), **farming(world, [0] * young, wood=40)))
    assert kinds_built(bridge).count("BT_APPLEFARM") == planted


@pytest.mark.parametrize(
    ("people", "owed", "planted"), [(30, False, 3), (60, True, 3), (60, False, 0)]
)
def test_when_the_trees_of_her_first_group_turn_ripe_the_other_half_comes_at_any_size_of_her_castle(
    people, owed, planted
):
    # held back for those trees, the farms are still due when her castle has outgrown its opening meanwhile (growth.opening);
    # a castle that never held any back is not measured by its opening
    p, said, notes, bridge, world, locked = seated()
    p.farms_owed = owed
    more = farming(world, [3] * 4, wood=40)
    more.update(population=people, housing=people + 20, peasants=0)
    p.step(scene(3, world, monks(1), **more))
    assert kinds_built(bridge).count("BT_APPLEFARM") == planted
    # with her second group planted nothing is owed any more: farms she loses later are her reckoning's business again
    assert not p.farms_owed


def test_trees_she_cannot_read_hold_no_farm_back():
    p, said, notes, bridge, world, locked = seated()
    more = farming(world, [0] * 4, wood=40)
    world.trees = TREE_HEAD + "\n1 2 2 300 200 3 9 9 3\n"  # the list names none of her apple trees
    p.step(scene(3, world, monks(1), **more))
    assert kinds_built(bridge).count("BT_APPLEFARM") == 3


def test_the_trees_are_looked_at_once_a_game_week_and_when_a_farm_has_come():
    p, said, notes, bridge, world, locked = seated()
    # nothing else to build: every view asks whether a farm may be planted
    p.no_place.update(code for code in run.PLAN if code != "BT_APPLEFARM")
    week = run.economy.WEEK_TICKS

    def tree_lists():
        return len([c for c in bridge.sent if "rohstoffkarte" in c])

    before = tree_lists()
    for tick in (week + 1, week + 2, week + 3):
        p.step(scene(tick, world, monks(1), **farming(world, [1])))
    assert bridge.builds() == [] and tree_lists() == before + 1
    p.step(scene(2 * week + 1, world, monks(1), **farming(world, [1])))
    assert tree_lists() == before + 2
    p.step(scene(2 * week + 2, world, monks(1), **farming(world, [1, 1])))  # a farm more
    assert tree_lists() == before + 3
    assert len([line for line in said if "wartet mit neuen Apfelplantagen" in line]) == 1


def test_without_the_list_of_buildings_no_farm_is_held_back():
    p, said, notes, bridge, world, locked = seated()
    more = farming(world, [1])
    del more["buildings"]["2:8"]
    p.step(
        scene(3, world, **more)
    )  # nobody to lead or to recruit: no list of buildings at this view
    assert kinds_built(bridge) == ["BT_APPLEFARM"]


def test_a_first_farm_of_a_group_that_was_not_built_is_forgotten():
    p, said, notes, bridge, world, locked = seated(order_ticks=5)
    p.step(scene(3, world, monks(1), **farming(world, [])))
    assert p.group_first is not None
    p.step(scene(20, world, monks(1), **farming(world, [])))  # the eye never showed it
    assert "not_built" in [o["result"] for o in notes.of("outcome")]
    assert p.group_first != (bridge.builds()[0]["x"], bridge.builds()[0]["y"])


def test_without_the_list_of_buildings_she_takes_the_place_the_game_offers():
    p, said, notes, bridge, world, locked = seated()
    # nobody to lead and no snapshot due: no list is asked for
    p.step(scene(3, world, wood=3, buildings=TOWN))
    assert not [c for c in bridge.sent if "lagebild" in c]
    assert (bridge.builds()[0]["x"], bridge.builds()[0]["y"]) == (102, 97)


@pytest.mark.usefixtures("archers_due")
def test_peasants_who_have_just_come_and_still_stand_at_her_keep_are_not_free_yet():
    # the lists of team probes 5 and 7 (24.12.2026): a new peasant stands at the keep in state 4 or 5 first - half of
    # them for 161 to 174 ticks - and walks to the fire then. The eye counts him from the start; workers and recruits
    # came from the peasants at the fire
    p, said, notes, bridge, world, locked = seated()
    standing = [
        (400 + i, 2, 1, HOME[0] + 3, HOME[1] + 9, 5, HOME[0] + 3, HOME[1] + 9) for i in range(4)
    ]
    stands = {"population": 30, "housing": 42, "buildings": AFTER_OPENING, "workers": STAFF}
    p.step(scene(3, world, standing, wood=50, gold=2000, **stands))
    assert bridge.builds() == [] and bridge.recruits() == []
    p.step(scene(4, world, standing, wood=50, gold=2000, peasants=7, **stands))
    # three at the fire: the guard of her keep is short and she has the gold, so they go to the post - a need that
    # is open comes before a new workplace (the second checker's P1)
    assert bridge.builds() == [] and bridge.recruits() == [ARCHER] * 3
    assert orders(notes, "recruit")[0]["because"]["idle_peasants"] == 3


# --- nothing without a purpose (Daniel 24.12.2026: "die einheiten haben ja eine intention sonst dürfen sie nicht
# gebaut werden ... Genauso auch alle bfehle und alle ausgaben") ---


def test_with_her_guard_complete_and_nothing_to_go_at_she_recruits_nobody_and_keeps_her_gold():
    p, said, notes, bridge, world, locked = seated()
    p.step(scene(3, world, archers(ARCHERS_HOME), gold=5000, peasants=10, buildings=POST))
    assert bridge.recruits() == [] and orders(notes, "recruit") == []


def test_swordsmen_are_recruited_against_the_army_that_comes_and_her_line_says_so():
    p, said, notes, bridge, world, locked = seated()
    units = archers(ARCHERS_HOME) + his_army(40)
    p.step(scene(3, world, units, gold=5000, peasants=10, buildings=POST))
    told = orders(notes, "recruit")[0]
    because = told["because"]
    assert (told["purpose"], because["against"]) == ("defence", 1)
    # of all she can have at the post those who win beside her guard for the least of what she has
    guard = {ARCHER: ARCHERS_HOME}
    kind, number = run.army.cheapest({MONK: 40}, guard, 32, 5000 - run.army.GOLD_RESERVE, 10)
    assert (told["unit_type"], because["missing"]) == (kind, number) and number > 0
    assert set(bridge.recruits()) == {kind} and len(bridge.recruits()) <= run.army.WAVE
    assert (
        "Takt 3: wirbt %d %s an. Zweck: Abwehr gegen Platz 1 (sein Heer auf dem Weg zu ihr oder "
        "seine Brandstifter an ihren Gebäuden) (es fehlen %d von %d). Gold 5000, freie Bauern 10."
        % (len(bridge.recruits()), run.RECRUITS[kind], because["missing"], because["size"])
    ) in said


def test_every_build_names_what_it_is_for_in_her_line_and_in_the_record():
    notes = Notes()
    p, said = taken_over(Bridge(), journal=notes)
    p.step(town(3))
    assert said[-1].startswith(
        "Takt 3: baut Holzfaellerhuette bei (102,97). Zweck: Holz zum Bauen. Holz 4,"
    )
    assert notes.of("decision")[0]["purpose"] == "wood"


def test_a_workplace_whose_ware_she_already_sells_is_built_for_the_gold_it_brings():
    assert run.economy.purpose("BT_WOODCUTTERSHUT") == "wood"
    assert run.economy.purpose("BT_WOODCUTTERSHUT", {run.economy.WOOD_WARE}) == "income"
    assert run.economy.purpose("BT_APPLEFARM", {run.economy.WOOD_WARE}) == "food"
    assert (
        run.economy.purpose("BT_HOVEL", {run.economy.WOOD_WARE, run.economy.FRUIT_WARE}) == "room"
    )


def test_every_purpose_she_can_name_has_its_words_and_stands_in_the_records_list():
    named = (
        set(run.army.PURPOSES)
        | set(run.economy.PURPOSE.values())
        | {"income", "gold", "popularity", "reserve", "castle"}
        | set(run.PURPOSE_OF.values())
    )
    assert named == set(run.record.PURPOSES) == set(run.PURPOSE_TEXT)


GRANARY_1, MARKET_1 = (
    (300, 190),
    (300, 230),
)  # where a granary and a market of place 1 stand in these tests


def slaves(count=6, at=HOME, first=61):
    return [(first + i, 2, 71, at[0], at[1] + 1) for i in range(count)]


def test_who_only_widens_a_moat_that_holds_becomes_a_peasant_again_and_hears_nothing_more(
    monkeypatch,
):
    """30 slaves dug on for 8,000 ticks while her next storm waited for men (matches of 01.01.2027)."""
    p, said, notes, bridge, world, locked = seated()
    strikes = {"purpose": "strike", "unit_type": 73, "missing": 40, "size": 40, "against": 1}
    monkeypatch.setattr(run.army, "needs", lambda s: [dict(strikes, what="lord")])
    asked = []
    monkeypatch.setattr(
        p.hands, "disband", lambda units, kind: asked.append((units, kind)) or units
    )
    picture = {
        "me": 2,
        "army": {"raiders": [61, 62, 63, 64, 65, 66]},
        "positions": {61 + n: HOME for n in range(6)},
        "home": HOME,
        "threats": {},
    }
    monkeypatch.setattr(p.council, "without_diggers", lambda s: s)
    monkeypatch.setattr(p.council.raids, "waiting", lambda s: s["army"]["raiders"])
    p.open_needs = [strikes]

    def frees(tick, gain=0.0, holds=180, raid=None, latest=picture):
        p.ring_work, p.mason.holds = types.SimpleNamespace(gain=gain, men=6), holds
        before = len(asked)
        p.disband(tick, latest, {"gold": 5000, "raid": raid}, 0)
        return asked[before:]

    assert frees(33, holds=0) == [], "somebody still walks in"
    assert frees(33, gain=5.0) == [], "there is still something to close"
    assert frees(33, raid=(1, 100, 6)) == [], "a raid waits for them"
    assert frees(33) == [([61, 62, 63, 64, 65], 71)]
    assert orders(notes, "disband")[0]["units"] == [61, 62, 63, 64, 65]
    assert "entlässt 5 Sklaven" in said[-1]
    # until the eye shows them as peasants nobody else is asked
    assert frees(36) == [] and p.disbanded == {61, 62, 63, 64, 65}
    only_one = dict(picture, army={"raiders": [66]})
    assert frees(40, latest=only_one) == [([66], 71)]


def his_houses(*rows):
    """(number, code, corner) -> rows of the bridge's list: houses of place 1."""
    return [(nr, 1, TABLE[code]["laufzeit"], *corner, 0, 0) for nr, code, corner in rows]


def fires_ordered(bridge):
    """[(units, building)] of every order to light a house."""
    found = [c["angriff"] for c in bridge.sent if "gebaeude" in c.get("angriff", ())]
    return [(order["einheiten"], order["gebaeude"]) for order in found]


def setting_off(p, world, units, tick=3):
    """The first views until her slaves set off, and the tick of the last one: for some of them she reckons what it brings."""
    for tick in range(tick, tick + 10):  # noqa: B020
        p.step(scene(tick, world, units))
        if p.council.raids.goals:
            return tick
    raise AssertionError("they do not set off")


def on_raid(notes):
    """[(verb, where to or which house, reason, units)] of every order to her slaves on a raid."""
    return [
        (
            o["verb"],
            o["building"] if o["verb"] == "burn" else tuple(o["to"]),
            o["because"]["reason"],
            o["units"],
        )
        for o in orders(notes)
        if o["mode"] == "raid"
    ]


def test_her_slaves_go_together_at_what_costs_the_enemy_most_and_she_says_what_she_reckons(
    monkeypatch,
):
    # an enemy who raises nobody after the start
    never = {True: [(0, 4)], False: [(0, 0)]}
    monkeypatch.setattr(run.army.raid.garrison, "TABLES", {2: never})
    p, said, notes, bridge, world, locked = seated()
    world.buildings = his_houses((45, "BT_GRANARY", GRANARY_1), (46, "BT_WOODCUTTERSHUT", MARKET_1))
    x, y = GRANARY_1
    his_archers = [
        (800 + i, 1, ARCHER, x + dx, y + dy)
        for i, (dx, dy) in enumerate([(9, 0), (-6, 2), (2, 9), (2, -6)])
    ]
    others, mine = monks(1) + his_archers, slaves()
    first = setting_off(p, world, others + mine)
    units = [nr for nr, *_ in mine]
    (sent,) = [event for event in notes.of("event") if event["name"] == "raid_sent"]
    assert (sent["tick"], sent["units"], sent["against"]) == (first, units, 1)
    ((goal, kind, number, chance),) = sent["goals"]
    assert (goal, kind, number) == (45, 19, 6) and 0.5 < chance < 1 and sent["ticks"] > 1000
    assert sent["gold"] == pytest.approx((run.raid.WORTH[19] + run.raid.PEOPLE) * chance, abs=1)
    assert 0.5 < sent["lost"] < 6
    lost = round(sent["lost"])
    line = (
        "Takt %d: 6 Sklaven ziehen zusammen gegen Platz 1 los. Sie sammeln sich bei (%d,%d), wo sie noch niemand "
        "trifft, und gehen dann alle zugleich hinein. Ziele: Kornspeicher (6). Nach ihrer Rechnung kostet das ihn %d "
        "Gold, und %d von ihnen fallen (%d Gold)."
        % (first, *sent["gather"], sent["gold"], lost, 5 * lost)
    )
    assert [text for text in said if "Sklaven" in text] == [line]
    assert p.board == {2: {45: pytest.approx(chance, abs=0.01)}}
    # they stand at her keep: the first order is one at a house (army.py, _sent_out). Then to the tile where they gather, on
    # together, and at the house
    corners = {45: GRANARY_1, 46: MARKET_1}
    nearest = min(corners, key=lambda nr: run.army.distance(corners[nr], sent["gather"]))
    assert fires_ordered(bridge) == [(units, nearest)]
    for tick in range(first + 1, first + 2000, 40):
        if len(fires_ordered(bridge)) > 1:
            break
        to = {
            nr: where for verb, where, _why, men in on_raid(notes) if verb == "move" for nr in men
        }
        mine = [(nr, 2, 71, *(to[nr] if to else (x, y - 40)), 101, x, y) for nr in units]
        p.step(scene(tick, world, others + mine))
    assert fires_ordered(bridge) == [(units, nearest), (units, 45)]
    reasons = [why for _verb, _where, why, _men in on_raid(notes)]
    assert sorted(set(reasons), key=reasons.index) == [
        "sets_out",
        "raid_gathers",
        "raid_covers",
        "raid_pays",
    ]
    assert [text for text in said if "Sklaven" in text] == [line]


def test_her_places_share_which_houses_their_slaves_go_at(monkeypatch):
    # a critique of 25.12.2026, both of her places raided: she did not see which goals were taken already
    real = run.situation.read
    monkeypatch.setattr(run.situation, "read", lambda *told: dict(real(*told), allies=[3, 4]))
    board = {
        3: {45: 0.6},
        4: {45: 0.9},
        5: {46: 0.9},
    }  # place 5 is on the other side: that she cannot know
    p, said, notes, bridge, world, locked = seated(board=board)
    world.buildings = his_houses((45, "BT_GRANARY", GRANARY_1), (46, "BT_MARKETPLACE", MARKET_1))
    last = setting_off(p, world, monks(1) + slaves())
    assert set(p.council.raids.goals.values()) == {46}
    assert board[3] == {45: 0.6} and sorted(board[2]) == [46]
    seen = []
    p.council.raids.decide = lambda s: seen.append(s["claimed"]) or {}
    p.step(scene(last + 1, world, monks(1) + slaves()))
    assert seen == [{45: pytest.approx(1 - 0.4 * 0.1)}]  # the slaves of two places go at it


def test_a_squad_is_told_once_also_when_none_of_them_is_left_at_the_next_view():
    p, said, notes, bridge, world, locked = seated()
    world.buildings = his_houses((45, "BT_GRANARY", GRANARY_1))
    last = setting_off(p, world, slaves())
    p.step(scene(last + 1, world))  # nobody to lead: she does not look at the list
    assert len([text for text in said if "ziehen zusammen" in text]) == 1
    assert notes.events().count("raid_sent") == 1


def test_her_raids_are_reckoned_up_once_a_month_and_only_when_something_has_changed():
    p, said, notes, bridge, world, locked = seated()
    month = run.economy.MONTH_TICKS
    houses = his_houses((45, "BT_GRANARY", GRANARY_1), (46, "BT_MARKETPLACE", (306, 190)))
    world.buildings = houses
    setting_off(p, world, monks(1) + slaves())
    there = slaves(4, at=(299, 190))
    p.step(scene(700, world, monks(1) + there))
    world.fires = {45}
    p.step(scene(740, world, monks(1) + there))
    world.fires = {45, 46}
    p.step(scene(790, world, monks(1) + slaves(3, at=(299, 190))))
    assert not [text for text in said if "Raubzüge bisher" in text]
    p.step(scene(month + 5, world, monks(1) + slaves(3, at=(299, 190))))
    worth = run.raid.WORTH[19] + run.raid.WORTH[26]
    (line,) = [text for text in said if "Raubzüge bisher" in text]
    assert line.startswith(
        "Takt %d: Ihre Raubzüge bisher: 6 Sklaven zogen los, 3 sind gefallen. 1 Gebäude haben sie angezündet, auf 1 "
        "weitere sprang das Feuer über. Das hat die Gegner rund %d Gold gekostet, gerechnet hatte sie mit "
        % (month + 5, worth)
    )
    (note,) = [event for event in notes.of("event") if event["name"] == "raids"]
    assert (note["worth"], note["lit"], note["spread"]) == (worth, [[19, 1]], [[26, 1]])
    assert (note["sent"], note["lost"]) == (6, 3)
    assert note["believed"] == 1 and "Darum" not in line
    # nothing new in the month after: nothing is said
    p.step(scene(2 * month + 5, world, monks(1) + slaves(3, at=(299, 190))))
    assert len([text for text in said if "Raubzüge bisher" in text]) == 1
    # raids whose plans did not come true: she says how much she still believes them
    p.council.raids.promised = 3 * (worth + run.raid.TRUST) - run.raid.TRUST
    p.step(scene(3 * month + 5, world, monks(1) + slaves(2, at=(299, 190))))
    last = [text for text in said if "Raubzüge bisher" in text][-1]
    assert last.endswith(" Darum glaubt sie der nächsten Rechnung nur zu 33 %.")
    assert [e for e in notes.of("event") if e["name"] == "raids"][-1]["believed"] == 0.33


def ways_asked(bridge):
    return [c["wegkarte"] for c in bridge.sent if "wegkarte" in c]


def test_the_map_of_ways_is_read_once_there_is_somebody_to_go_and_somewhere_to_go_to():
    p, said, notes, bridge, world, locked = seated()
    p.step(scene(3, world, monks(1) + slaves()))
    assert ways_asked(bridge) == []  # no house of his yet
    world.buildings = his_houses((45, "BT_GRANARY", GRANARY_1))
    p.step(scene(4, world, monks(1)))
    assert ways_asked(bridge) == []  # nobody who could go there
    for tick in (5, 6):
        p.step(scene(tick, world, monks(1) + slaves()))
    assert ways_asked(bridge) == [{"x0": 0, "y0": 0, "x1": 399, "y1": 399}]
    # a month later the ground around his keep, for walls and moats of his
    p.step(scene(5 + run.roads.MONTH, world, monks(1) + slaves()))
    x, y = OTHER
    assert ways_asked(bridge)[1:] == [{"x0": x - 50, "y0": y - 50, "x1": 394, "y1": y + 50}]


def test_her_shooters_stand_in_a_ring_once_she_knows_the_ground_and_she_says_it_once():
    p, said, notes, bridge, world, locked = seated()
    world.buildings = his_houses((45, "BT_GRANARY", GRANARY_1))
    for tick in (5, 6, 7):
        p.step(scene(tick, world, archers(8) + slaves()))
    posts = {nr: tile for nr, tile in p.council.ring.items()}
    assert len(posts) == 8 and len({*posts.values()}) == 8
    walked = [tile for units, tile in bridge.walks() if units[0] in posts]
    assert {*map(tuple, walked)} >= {*posts.values()}
    assert len([line for line in said if "im Ring um den Bergfried" in line]) == 1


@pytest.mark.parametrize("aside", [(), (1,)])
def test_the_ground_of_a_beaten_lord_is_read_once_more_when_his_castle_goes_and_her_men_hear_of_it(
    aside,
):
    """It stands for some 300 ticks after his fall. The castle of a place left aside is none that is gone."""
    world, bridge = World(), Bridge(keeps=FOUR_KEEPS)
    p = run.Player(bridge, TABLE, world, [].append, slot=2, journal=Notes(), aside=aside)
    for tick in (1, 2):
        p.step(team_view(tick, entries=(1, 1)))
    men = assassins(4, at=FOUR_KEEPS[2])
    lords = [(900 + place, place, LORD, *tile) for place, tile in FOUR_KEEPS.items()]
    p.step(team_scene(3, world, men + lords))
    p.step(team_scene(4, world, men + lords[:3]))
    assert 4 not in p.pictured["keeps"] and p.pictured["gone"] == 0 and len(ways_asked(bridge)) == 1
    castle_gone = team_scene(5, world, men + lords[:3])
    del castle_gone["buildings"]["4:41"]
    p.step(castle_gone)
    (x0, y0), (x1, y1) = (
        tuple(min(max(at + off, 0), 399) for at in FOUR_KEEPS[4]) for off in (-50, 50)
    )
    assert ways_asked(bridge)[1:] == [{"x0": x0, "y0": y0, "x1": x1, "y1": y1}]
    assert p.pictured["gone"] == 1


def test_without_the_map_of_ways_her_slaves_stay_at_home_and_she_notes_it_once():
    p, said, notes, bridge, world, locked = seated(bridge=Bridge(silent={"wegkarte": 9}))
    world.buildings = his_houses((45, "BT_GRANARY", GRANARY_1))
    for tick in range(3, 15):
        p.step(scene(tick, world, monks(1) + slaves()))
    assert on_raid(notes) == [] and p.council.raids.goals == {}
    assert notes.events().count("ways_unknown") == 1
    assert not [line for line in said if "ging nicht" in line]


def test_what_her_men_have_to_fear_is_reckoned_once_a_look(monkeypatch):
    p, said, notes, bridge, world, locked = seated()
    world.buildings = his_houses((45, "BT_GRANARY", GRANARY_1), (46, "BT_MARKETPLACE", (306, 190)))
    reckoned, scene_of = [], p.roads.scene
    monkeypatch.setattr(p.roads, "scene", lambda *a: reckoned.append(1) or scene_of(*a))
    most = 0
    for tick in range(3, 15):
        del reckoned[:]
        p.step(scene(tick, world, monks(1) + slaves() + assassins()))
        most = max(most, len(reckoned))
    assert most == 1


def test_her_men_know_at_every_look_which_tiles_burn():
    p, said, notes, bridge, world, locked = seated()
    world.buildings = his_houses((45, "BT_GRANARY", GRANARY_1))
    p.step(scene(3, world, monks(1) + slaves()))
    for tick, tile in ((4, (300, 200)), (5, (301, 200))):
        world.flames = [tile]
        p.step(scene(tick, world, monks(1) + slaves()))
        assert p.roads.lay().flames == {run.roads.ways.cell(tile)}
    # the bridge writes them down together with the units and the buildings
    assert p.lists(6)["flames"].splitlines() == ["x y", "301 200"]


def test_a_raid_that_pays_gets_slaves_from_the_peasants_no_work_waits_for():
    p, said, notes, bridge, world, locked = seated()
    guard = archers(ARCHERS_HOME)
    world.buildings = his_houses((45, "BT_GRANARY", GRANARY_1))  # not worth a strike yet
    more = {"gold": 1000, "buildings": dict(AFTER_OPENING), "workers": STAFF}
    p.step(scene(3, world, guard, peasants=run.army.SPARE - 1, **more))
    assert not [need for need in p.open_needs if need["purpose"] == "raid"]
    # with them she reckons for some views what a raid would bring
    for tick in range(4, 14):
        p.step(scene(tick, world, guard, peasants=run.army.SPARE, **more))
        need = [need for need in p.open_needs if need["purpose"] == "raid"]
        if need:
            break
    (need,) = need
    assert (need["unit_type"], need["missing"], need["against"]) == (71, run.raid.SQUAD, 1)
    assert [text for text in said if "wirbt 5 Sklaven an. Zweck: Raubzug gegen Platz 1" in text]


@pytest.mark.parametrize("without", [(), ("strike", "raid", "riders")])
def test_what_is_switched_off_gets_no_men(monkeypatch, without):
    """For a match that is to show her economy: no gold and no peasant of hers goes into an attack."""
    p, said, notes, bridge, world, locked = seated(without=without)
    monkeypatch.setattr(p, "his_assassins", lambda picture: {})
    monkeypatch.setattr(p.council.strikes, "_long", lambda s, plan: False)
    world.buildings = his_houses(*HIS_CASTLE)
    more = {"gold": 1000, "buildings": dict(AFTER_OPENING), "workers": STAFF}
    purposes = set()
    for tick in range(3, 14):
        p.step(scene(tick, world, archers(ARCHERS_HOME), peasants=run.army.SPARE, **more))
        purposes |= {need["purpose"] for need in p.open_needs}
    recruited = {order["purpose"] for order in orders(notes, "recruit")}
    attacks = {"strike", "raid", "escort", "harry"}
    assert bool(purposes & attacks) == bool(recruited & attacks) == (not without)
    assert p.strike_first is False or not without


def test_a_part_that_does_not_exist_is_not_switched_off_in_silence(monkeypatch, capsys):
    assert set(run.SWITCH_TEXT) == set(run.army.SWITCHES)
    said = []
    monkeypatch.setattr(run, "say", said.append)
    # said before anything of the game or of Windows is loaded
    monkeypatch.setattr(run, "load", lambda *what: pytest.fail("she went on"))
    assert run.main(["--without", "strike,rades"]) == 1
    assert "rades" in said[-1]


def test_every_house_worth_a_raid_has_a_name_in_her_lines():
    assert set(run.raid.WORTH) == set(run.HOUSES)


Front = run.army.strike.Front


def assassins(count=6, at=HOME, first=71):
    return [(first + i, 2, 73, at[0], at[1] + 1) for i in range(count)]


HIS_CASTLE = (
    (45, "BT_GRANARY", GRANARY_1),
    (46, "BT_MARKETPLACE", (306, 190)),
    (47, "BT_HOVEL", (290, 185)),
)
AT_HIS_GRANARY = (299, 191)


@pytest.mark.parametrize(
    "his_lord, what, aim",
    [([], "houses", "die Gebäude"), ([(5, 1, LORD, *OTHER)], "lord", "der Lord")],
)
def test_her_first_strike_is_recruited_from_the_first_peasant_no_work_waits_for(
    monkeypatch, his_lord, what, aim
):
    # Daniel asked for raids by assassins from the start of a match on (25.12.2026), and for his lord (26.12.2026)
    p, said, notes, bridge, world, locked = seated()
    # an enemy who has no assassins himself: one who gets as many as she does is safer from her at first
    monkeypatch.setattr(p, "his_assassins", lambda picture: {})
    monkeypatch.setattr(p.council.strikes, "_long", lambda s, plan: False)  # worth more than work
    units = archers(ARCHERS_HOME) + his_lord
    world.buildings = his_houses(*HIS_CASTLE)
    more = {"gold": 1000, "buildings": dict(AFTER_OPENING), "workers": STAFF}
    p.step(scene(3, world, units, peasants=2, **more))
    need = p.open_needs[0]
    assert (need["purpose"], need["unit_type"], need["against"]) == ("strike", 73, 1)
    assert (need["what"], need["size"]) == (what, p.council.strikes.planned[2].men)
    assert [c["werbe"]["typ"] for c in bridge.sent if "werbe" in c] == [73, 73]
    assert [order["aim"] for order in orders(notes, "recruit")] == [what]
    purpose = "Zweck: Schlag gegen Platz 1, Ziel: %s" % aim
    assert [text for text in said if "wirbt 2 Meuchelmörder an. " + purpose in text]


def as_told(notes, units):
    """The same units where her last orders have brought them: whoever was sent to a tile stands there."""
    to = {nr: order["to"] for order in orders(notes, "move") for nr in order["units"]}
    return [(nr, owner, kind, *to.get(nr, (x, y))) for nr, owner, kind, x, y in units]


def before_his_castle(p, world):
    """Six assassins of hers who have set off and stand out of his sight before the houses of HIS_CASTLE."""
    world.buildings = his_houses(*HIS_CASTLE)
    p.step(scene(3, world, monks(1) + assassins()))
    p.council.strikes.squads[0].route = [(270, 186)]
    return assassins(at=(270, 185))


def test_her_assassins_set_off_together_and_she_says_so_once():
    p, said, notes, bridge, world, locked = seated()
    world.buildings = his_houses(*HIS_CASTLE)
    p.step(scene(3, world, monks(1) + assassins()))
    way = p.council.strikes.squads[0].route
    p.step(scene(33, world, monks(1) + [unit + (101, *way[-1]) for unit in assassins()]))
    (line,) = [text for text in said if "Meuchelmörder" in text]
    assert line.startswith(
        "Takt 3: 6 Meuchelmörder ziehen zusammen gegen die Gebäude von Platz 1. An seiner Burg stehen jetzt 0"
    )
    (sent,) = [event for event in notes.of("event") if event["name"] == "strike_sent"]
    assert (sent["units"], sent["against"]) == ([71, 72, 73, 74, 75, 76], 1)
    assert (sent["aim"], sent["chance"]) == ("houses", 0) and sent["gold"] > 0
    (told,) = [o for o in orders(notes, "move") if o["mode"] == "strike"]
    assert told["units"] == sent["units"] and told["because"]["reason"] == "strike_gathers"
    # nothing is in their way there: they hear at once where they gather
    assert len(way) > 1 and told["to"] == sent["gather"] == list(way[-1])
    front = p.fronts[2]  # for her other places: six of them are on their way to him
    ((ticks, number),) = front.comes[1]
    assert front._replace(home=None) == Front({1: 6}, {}, {}, comes={1: [(ticks, 6)]})
    assert ticks > 0 and number == 6 and front.home.men == 0


def test_who_goes_at_his_houses_until_the_others_come_for_his_lord_says_so():
    p, said, notes, bridge, world, locked = seated()
    world.buildings = his_houses(*HIS_CASTLE)
    strikes, aims = p.council.strikes, run.army.strike.aims
    then = aims.Aim(1, "lord", 9, 6000, 900, 1.0, 5.0, 1200)
    first = aims.Aim(1, "houses", 6, 500, 900)
    strikes.aims.choose = lambda s, have, out=None, _anew=None: aims.Plan(first, then, 15, 0.5)
    strikes._long = lambda s, plan: False  # the others are worth more to her than work
    p.step(scene(3, world, monks(1) + assassins()))
    (line,) = [text for text in said if "ziehen zusammen gegen" in text]
    assert line.endswith(
        "Danach warten sie dort auf Verstärkung (9 Mann) und gehen mit ihr an seinen Lord."
    )


def test_a_wave_of_her_assassins_is_said_and_noted_once_with_its_houses_and_what_she_expects():
    p, said, notes, bridge, world, locked = seated()
    there = before_his_castle(p, world)
    for tick in (2000, 2010):
        p.step(scene(tick, world, monks(1) + there))
    worth = sum(run.raid.WORTH[kind] for kind in (19, 26, 1))
    assert [text for text in said if "Welle" in text] == [
        "Takt 2000: Welle gegen Platz 1: 3 Meuchelmörder gehen aus der Deckung zugleich an 3 Gebäude: Kornspeicher, "
        "Markt, Hütte. Die sind %d Gold wert. Nach Abzug ihrer Verluste rechnet sie mit %d Gold Gewinn."
        % (worth, worth)
    ]
    (noted,) = [event for event in notes.of("event") if event["name"] == "strike_wave"]
    assert (noted["against"], noted["worth"], noted["gold"]) == (1, worth, worth)
    assert noted["goals"] == [[45, 19, 1], [46, 26, 1], [47, 1, 1]] and len(noted["units"]) == 3
    # each of them has heard where to go, and why
    sent = [o for o in orders(notes, "move") if o["because"]["reason"] == "strike_covers"]
    assert sorted(nr for o in sent for nr in o["units"]) == noted["units"]
    assert p.board[2] == {45: 1.0, 46: 1.0, 47: 1.0}


def test_what_each_of_her_fighters_is_at_and_every_way_she_looked_at_go_beside_the_record():
    p, said, notes, bridge, world, locked = seated()
    there = before_his_castle(p, world)
    p.step(scene(2000, world, monks(1) + there))
    known = {}
    for line in notes.of("intent"):
        known.update((nr, line) for nr in line["units"])
    assert set(known) == {unit[0] for unit in monks(1) + there}, "nobody is left out"
    assert all(line["because"]["reason"] and line["goal"] for line in known.values())
    wave = [line for line in known.values() if line["because"]["reason"] == "strike_covers"]
    # where he waits until all are there, then his house, then back to the others - and the way tile by tile, only its turns
    assert sorted(line["then"][0]["building"] for line in wave) == [45, 46, 47]
    assert all(len(line["way"]) > 1 and line["way"][-1] == line["goal"]["to"] for line in wave)
    assert all(line["ticks"] > 0 and line["costs"] == 0 for line in wave), "out of sight"
    looked = [
        line
        for line in notes.of("ways")
        if set(line["units"]) & {line["units"][0] for line in wave}
    ]
    assert looked and all(line["ways"][0]["way"] and "falls" in line["ways"][0] for line in looked)
    assert not [line for line in said if "keinen Auftrag" in line]
    many = len(notes.of("intent"))
    p.step(scene(2001, world, monks(1) + there))
    assert len(notes.of("intent")) == many, "nothing is said twice"


def test_fighters_who_are_in_no_part_of_her_plan_are_named_once():
    p, said, notes, bridge, world, locked = seated()
    real = p.council.book.look

    def without_the_monks(council, s, plan, men):
        found = real(council, s, plan, men)
        p.council.book.idle = [nr for nr in men if s["kinds"][nr] == 37]
        return found

    p.council.book.look = without_the_monks
    for tick in (3, 40):
        p.step(scene(tick, world, monks(2)))
    line = "Diese Einheiten haben keinen Auftrag und keinen Grund: 2 "
    assert len([text for text in said if text.startswith("Takt 3: " + line)]) == 1
    assert not [text for text in said if text.startswith("Takt 40: Diese Einheiten")]
    (noted,) = [entry for entry in notes.of("intent") if entry.get("idle")]
    assert (noted["tick"], len(noted["units"])) == (3, 2)


def test_a_hunt_for_soldiers_who_stand_away_is_said_and_noted_once():
    p, said, notes, bridge, world, locked = seated()
    there = before_his_castle(p, world)
    world.buildings = []
    strays = [(80 + n, 1, 24, OTHER[0] - 12, OTHER[1] - 14 + n) for n in range(2)]
    for tick in (2000, 2010):
        p.step(scene(tick, world, monks(1) + there + [*strays, (90, 1, 72, *strays[0][3:])]))
    assert [text for text in said if "Soldaten von Platz 1 los" in text] == [
        "Takt 2000: 2 Meuchelmörder gehen zusammen auf 3 Soldaten von Platz 1 los, die abseits stehen: Lanzenträger (2 mal), "
        "Schleuderer. Die haben ihn 68 Gold gekostet, und ohne sie hat es ihr Sturm auf seinen Lord leichter. Die anderen 4 "
        "warten solange zusammen."
    ]
    (noted,) = [event for event in notes.of("event") if event["name"] == "strike_hunt"]
    assert (noted["against"], noted["worth"]) == (1, 2 * 28 + 12) and 0 < noted["gold"] < 68
    assert noted["goals"] == [[80, 24], [81, 24], [90, 72]] and len(noted["units"]) == 2
    assert noted["fall"] >= 0 and noted["ticks"] > 0
    # she says it once, not again with each of their orders
    assert not [text for text in said if "strike_hunts" in text]
    # and what she held against each other is in the record
    (thinks,) = [event for event in notes.of("event") if event["name"] == "strike_thinks"]
    assert (thinks["does"], thinks["against"], len(thinks["units"])) == ("hunt", 1, 6)
    assert set(thinks["units"]) > set(noted["units"])
    assert (
        thinks["hunt"] > max(thinks["now"], thinks["later"], thinks["wave"]) and "ticks" in thinks
    )


def test_when_they_set_off_for_his_lord_she_says_how_likely_he_falls_and_what_else_there_was(
    monkeypatch,
):
    p, said, notes, bridge, world, locked = seated()
    world.buildings = his_houses(*HIS_CASTLE)
    # nobody hides beside him: with 20 assassins of his there she would go at his houses instead
    monkeypatch.setattr(p, "his_assassins", lambda picture: {})
    p.step(scene(3, world, monks(1) + assassins(20) + [(5, 1, LORD, *OTHER)]))
    (line,) = [text for text in said if "ziehen zusammen gegen" in text]
    assert "20 Meuchelmörder ziehen zusammen gegen den Lord von Platz 1." in line
    assert "Er fällt in 100 von 100 Fällen." in line
    assert "zur Wahl standen auch die Gebäude von Platz 1 (" in line
    (sent,) = [event for event in notes.of("event") if event["name"] == "strike_sent"]
    assert (sent["aim"], sent["chance"], sent["against"]) == ("lord", 1.0, 1)
    first, second = sent["choices"]  # enemy, whether it is his lord, men, gold, ticks
    assert (first[:2], second[:2]) == ([1, 1], [1, 0])
    assert first[3] == sent["gold"] > second[3]
    # fewer would do: when nothing else is worth it the others go along
    assert first[2] <= len(sent["units"]) == 20


def a_storm(left=105000.0, luck=None, hers=16, why=None):
    """What strike.py hands on of a storm (Press) at a lord with 105000 health: reckoned with 900 gold, 8 of 10 cases, 3 men and
    700 ticks."""
    castle, reckoned = types.SimpleNamespace(goal=105000.0), (900.0, 0.8, 3.0, 700.0)
    press = run.army.strike.Press(
        5, [(1, 1)], castle, [(0, 15000)] * 20, reckoned, 1000, full=105000.0
    )
    press.left, press.luck, press.hers, press.why = left, luck, hers, why
    press.went = set(range(hers))
    return press


def test_she_names_the_tile_that_bars_the_way_of_a_storm_and_what_stands_there():
    """20 storms in 14 matches turned round before a wall that had not been there (01.01.2027), and nobody could tell what it was."""
    for what, name in (("gate", "ein Tor, das zu ist"), ("wall", "eine Mauer")):
        for how, why in (("breaks_off", "walled"), ("breaks_off", "moved")):
            p, said, *_ = seated()
            press = a_storm(why=why)
            press.barred = (130, 271), what
            p.storms_out(900, [(1, how, [1, 2], press)])
            tail = " Versperrt ist (130,271), dort steht %s." % name
            assert said[0].endswith(tail) is (why == "walled")


@pytest.mark.parametrize(
    "how, units, press, line, health",
    [
        (
            "begins",
            list(range(16)),
            a_storm(),
            "16 Meuchelmörder gehen zugleich an den Lord von Platz 1. Nach ihrer Rechnung fällt er in 80 von 100 Fällen, "
            "und 3 von ihnen fallen dabei.",
            105000,
        ),
        (
            "breaks_off",
            [1, 2],
            a_storm(90000.0),
            "Ihre 2 Meuchelmörder lassen vom Lord von Platz 1 ab: Weiterzugehen kostet mehr, als es bringt.",
            90000,
        ),
        (
            "breaks_off",
            [1, 2],
            a_storm(90000.0, luck=1.9),
            "Ihre 2 Meuchelmörder lassen vom Lord von Platz 1 ab: Weiterzugehen kostet mehr, als es bringt. Die Verluste "
            "wären am Ende 1,9 mal so hoch wie gerechnet - damit rechnet sie ab jetzt mit.",
            90000,
        ),
        (
            "breaks_off",
            [1, 2],
            a_storm(why="moved"),
            "Ihre 2 Meuchelmörder lassen vom Lord von Platz 1 ab: Er steht jetzt woanders. Sie suchen den Weg zu ihm neu.",
            105000,
        ),
        (
            "breaks_off",
            [1, 2],
            a_storm(why="stuck"),
            "Ihre 2 Meuchelmörder lassen vom Lord von Platz 1 ab: Sie kommen nicht an ihn heran.",
            105000,
        ),
        (
            "wins",
            [1, 2, 3],
            a_storm(400.0, luck=1.25),
            "Der Lord von Platz 1 ist gefallen und mit ihm seine Burg. Von 16 Meuchelmördern leben noch 3. Die Verluste "
            "waren 1,2 mal so hoch wie gerechnet - damit rechnet sie ab jetzt mit.",
            0,
        ),
        (
            "fails",
            [],
            a_storm(26250.0, luck=2.0),
            "Der Sturm auf den Lord von Platz 1 ist gescheitert: Alle 16 Meuchelmörder sind gefallen. Er hat noch 25 % "
            "seiner Gesundheit. Die Verluste waren 2,0 mal so hoch wie gerechnet - damit rechnet sie ab jetzt mit.",
            26250,
        ),
    ],
)
def test_what_became_of_a_storm_she_says_and_writes_down(how, units, press, line, health):
    # of the men beside his lord 16 are her own, the others her ally's
    p, said, notes, *_ = seated()
    p.storms_out(900, [(1, how, units, press)])
    assert said == ["Takt 900: " + line]
    (told,) = [event for event in notes.of("event") if event["name"].startswith("storm_")]
    assert (told["name"], told["units"], told["against"]) == ("storm_" + how, units, 1)
    assert (told["health"], told["luck"], told["chance"]) == (health, press.luck, 0.8)


def test_who_came_later_counts_among_those_who_went_at_him():
    """Of 44 of them 53 were alive, she said in probe 45 (27.12.2026)."""
    p, said, *_ = seated()
    press = a_storm(luck=0.8)
    press.went |= set(range(16, 30))
    p.storms_out(900, [(1, "wins", list(range(21)), press)])
    assert "Von 30 Meuchelmördern leben noch 21." in said[0]


def test_what_a_storm_has_taught_her_she_knows_in_this_match_and_in_the_next_one(tmp_path):
    path, more = str(tmp_path / "matches" / "worths.jsonl"), {"game_key": "vanilla:1"}
    p, said, notes, *_ = seated(experience=path, **more)
    p.storms_out(900, [(1, "begins", [1], a_storm()), (1, "wins", [1], a_storm(luck=1.25))])
    today = run.army.strike.aims.RECKONING
    run.remember(
        path, {"game": "liga:2", "tick": 5, "storm": 3.0, "reckoning": today}
    )  # another balance
    # what a storm taught her when she reckoned otherwise says nothing to her now
    run.remember(path, {"game": "vanilla:1", "tick": 5, "storm": 3.5, "reckoning": today - 1})
    run.remember(path, {"game": "vanilla:1", "tick": 5, "storm": 3.6})
    with open(path, "a", encoding="utf-8") as lines:
        lines.write(
            '{"game": "vanilla:1", "sto'
        )  # a program that was closed in the middle of a line
    assert run.lessons(path, "vanilla:1") == [1.25]
    assert run.lessons(str(tmp_path / "none.jsonl"), "vanilla:1") == run.lessons(None, "x") == []
    # a line about a storm is no month end of hers
    assert run.experience(path, "vanilla:1") == ({}, 0)
    # her places learn into one list, and all of them reckon with it
    learnt = run.lessons(path, "vanilla:1")
    here, there = (seated(learnt=learnt)[0].council.strikes.aims for _ in range(2))
    there.learnt.append(4.0)
    assert here.learnt is learnt and here.luck[-1] == 4.0


def test_when_a_lord_has_fallen_the_storm_on_him_is_won_and_his_houses_are_nobodys_goal():
    """His keep, his houses and his men stand for some 300 ticks more. In probes 18 to 21 of 27.12.2026 every storm that brought a
    lord down was broken off at that moment, and she learnt from the bad ones only."""
    p, said, notes, bridge, world, locked = seated()
    world.buildings, his = his_houses(*HIS_CASTLE), [(80, 1, ARCHER, *AT_HIS_GRANARY)]
    men = assassins(4, at=OTHER)
    p.step(scene(3, world, [*men, *his, (5, 1, LORD, *OTHER)]))
    assert 1 in p.pictured["keeps"] and p.pictured["houses"]
    strikes = p.council.strikes
    press = a_storm(400.0, hers=4)
    press.beside = 1
    strikes.squads = [
        run.army.strike.Squad([nr for nr, *_ in men], 1, [men[0][3:5]], 3, inside=True)
    ]
    strikes.squads[0].storm = press
    p.step(scene(4, world, [*men, *his]))
    assert (
        1 not in p.pictured["keeps"] and p.pictured["houses"] == {} and 80 in p.pictured["hostile"]
    )
    (told,) = [event for event in notes.of("event") if event["name"].startswith("storm_")]
    assert (told["name"], told["against"], told["health"]) == ("storm_wins", 1, 0)
    assert strikes.tally["lords"] == 1 and strikes.squads == []
    # in the next match his lord may be somebody she has not seen yet
    p.new_match()
    assert p.lords == set()


def test_a_view_without_the_list_of_units_tells_nothing_twice(tmp_path):
    """She said the end of a storm again at every view until she had the lists once more, and wrote what it had taught her into
    her experience each time (the thirteenth checker, 27.12.2026)."""
    path = str(tmp_path / "worths.jsonl")
    p, said, notes, bridge, world, locked = seated(experience=path, game_key="vanilla:1")
    p.step(scene(3, world, monks(1) + assassins()))
    seen, strikes = p.pictured, p.council.strikes
    told = p.fronts[2] = Front({1: 6}, {}, {})
    decide = strikes.decide

    def ends(s):
        orders = decide(s)
        strikes.storms = [(1, "wins", [1], a_storm(luck=1.25))]
        return orders

    strikes.decide = ends
    p.lead({"tick": 40}, dict(seen, tick=40))
    p.fronts[2] = told
    for tick in (50, 60):
        p.lead({"tick": tick}, dict(seen, tick=tick, blind=True, positions={}))
    assert len([line for line in said if "ist gefallen" in line]) == 1
    assert run.lessons(path, "vanilla:1") == [1.25]
    # and her other places go on with what they have heard of these last
    assert p.fronts[2] is told
    p.lead({"tick": 70}, dict(seen, tick=70))
    assert p.fronts[2] is not told


def test_her_program_brings_along_what_the_storms_of_earlier_matches_have_taught_her(
    monkeypatch, tmp_path
):
    monkeypatch.setattr(run, "lessons", lambda path, game: [path, game])
    learnt = starter_run(monkeypatch, tmp_path, [(view(1), 1), (view(2), 2)])["learnt"]
    path, game = learnt
    assert path == str(tmp_path / "matches" / run.EXPERIENCE) and game


@pytest.mark.parametrize(
    "there, begins",
    [(0, "Sie will 9 Meuchelmörder anwerben."), (3, "3 Meuchelmörder warten, bis sie 9 sind.")],
)
def test_on_guard_she_says_for_whom_she_waits_and_what_for(there, begins):
    p, said, notes, bridge, world, locked = seated()
    waits_for(p, 9, "houses")
    p.step(scene(3, world, monks(1) + assassins(there)))
    (line,) = [text for text in said if "stehen Wache am Bergfried" in text]
    assert line.endswith(
        begins
        + " Dann ziehen sie gegen Platz 1 (Ziel: die Gebäude): Mit so vielen bringt es am meisten."
    )


def test_what_she_has_for_the_men_of_a_strike():
    seen, reserve = [], run.army.GOLD_RESERVE
    p, said, notes, bridge, world, locked = seated(first={"gold": reserve + 900})
    guard, more = archers(ARCHERS_HOME - 2), {"popularity": 100, **settled()}
    p.muster = lambda view, picture: None  # nobody is recruited, and what is open stays open
    p.pays = lambda tick, gold: None  # and what she builds here is another test's
    p.castle_wants = lambda *_: 0  # nor has her castle a use for gold here
    p.lead = lambda view, picture: seen.append(picture["means"])
    # her first look, 60 gold more, 100 less, 140 more: at a look she knows what came in until the one before
    for tick, gold in ((3, 900), (103, 960), (203, 860), (303, 1000), (403, 900)):
        p.step(scene(tick, world, guard, gold=reserve + gold, peasants=3, **more))
    assert [means["gold"] for means in seen] == [880, 960, 860, 1000, 900]
    assert [round(means["income"] * MONTH) for means in seen] == [0, 0, 60, 0, 100]
    assert seen[-1]["arrivals"] == run.army.ticks_per_peasant(100)
    # what her defence lacks comes first
    p.open_needs = [
        {"purpose": "defence", "unit_type": SWORDSMAN, "missing": 2},
        {"purpose": "raid", "unit_type": ARCHER, "missing": 2},  # these come last
    ]
    p.step(scene(MONTH + 200, world, guard, gold=reserve + 900, peasants=3, **more))
    assert seen[-1]["gold"] == 900 - 2 * run.army.PRICE[SWORDSMAN]


def worth_at(looks, paid=(), prices=None):
    """Her income for a game month, by what her gold and her goods were at these looks [(tick, gold, goods)]."""
    p, *_ = seated()
    p.prices, p.paid = prices or {W.WOOD: 1.0, W.FRUIT: 4.0}, []
    p.wealth = [(tick, gold + p.goods_worth(goods)) for tick, gold, goods in looks]
    for tick, gold in paid:
        p.pays(tick, gold)
    return round(p.income() * MONTH)


def test_what_came_in_and_was_spent_at_once_is_her_income_too():
    looks = [(1000, 100, {}), (1000 + MONTH, 40, {})]
    assert worth_at(looks) == 0
    # three men for 60 gold each in that month; what she orders at the last look does not show yet
    assert worth_at(looks, paid=[(1000, 60), (1300, 60), (1799, 60), (1000 + MONTH, 60)]) == 120
    # and what she paid before it was gone at its beginning
    assert worth_at(looks, paid=[(999, 500), (1300, 180)]) == 120


def test_what_she_sells_of_her_first_goods_is_no_income_but_what_her_people_bring_home_is():
    first = (0, 1000, {W.WOOD: 100, W.FRUIT: 50, 99: 7})  # the market does not take the last ware
    sold = (MONTH, 1300, {})
    assert worth_at([first, sold]) == 0
    assert worth_at([first, (MONTH, 1000, {W.WOOD: 100, W.FRUIT: 80})]) == 30 * 4
    assert worth_at([first, (MONTH, 1000, {W.WOOD: 100, W.FRUIT: 20})]) == 0  # they ate more


def test_her_income_is_that_of_the_last_month_and_of_no_less_than_one():
    looks = [(0, 0, {}), (100, 700, {}), (200, 700, {}), (150 + MONTH, 710, {})]
    # from the last look that lies a month back or more: that of tick 100
    assert worth_at(looks) == round(10 * MONTH / (50 + MONTH))
    assert worth_at([(100, 0, {}), (200, 40, {})]) == 40, (
        "nobody knows whether it goes on like this"
    )
    assert worth_at([]) == worth_at([(100, 0, {})]) == 0


def test_she_knows_what_she_has_paid_for_men_wood_and_buildings():
    p, said, notes, bridge, world, locked = seated()
    waits_for(p, 16)
    start = {"buildings": {"2:19": 1, "2:26": 1}, "popularity": 100}
    p.step(scene(3, world, gold=1260, peasants=5, **start))
    wood = bridge.buys().count(W.WOOD) * run.economy.LOT * p.buying[W.WOOD]
    assert wood > 0 and sum(gold for _, gold in p.paid) >= wood
    p, said, notes, bridge, world, locked = seated()
    waits_for(p, 4)
    p.step(scene(3, world, archers(ARCHERS_HOME), gold=900, peasants=4, **settled()))
    men = sum(line["number"] for line in orders(notes, "recruit"))
    built = (
        [p.price[line["code"]] for line in orders(notes, "build")] if orders(notes, "build") else []
    )
    cost = sum(price["gold"] + price["wood"] * p.prices[W.WOOD] for price in built)
    assert men > 0
    assert sum(gold for _, gold in p.paid) == men * run.army.PRICE[run.army.ASSASSIN] + cost


def test_when_all_of_a_wave_are_there_they_tear_down_and_each_house_is_said_once():
    p, said, notes, bridge, world, locked = seated()
    there = before_his_castle(p, world)
    for tick in (2000, 2100, 2130):
        p.step(scene(tick, world, monks(1) + there))
        there = as_told(notes, there)
    razed = orders(notes, "raze")
    assert {o["because"]["reason"] for o in razed} == {"strike_house"}
    assert fires_ordered(bridge) == [(o["units"], o["building"]) for o in razed]
    assert sorted((o["tick"], o["building"], len(o["units"])) for o in razed) == [
        (2100, 45, 1),
        (2100, 46, 1),
        (2100, 47, 1),
    ]
    assert sorted(text for text in said if "abzureißen: " in text) == [
        "Takt 2100: 1 Meuchelmörder beginnt bei Platz 1 abzureißen: %s." % name
        for name in ("Hütte", "Kornspeicher", "Markt")
    ]


def test_at_the_end_of_a_month_she_reckons_up_what_her_strikes_have_come_to():
    p, said, notes, bridge, world, locked = seated()
    there = before_his_castle(p, world)
    for tick in (2000, 2100, 2130):
        p.step(scene(tick, world, monks(1) + there))
        there = as_told(notes, there)
    # the granary falls, and one of those who wait
    (at_it,) = [o["units"][0] for o in orders(notes, "raze") if o["building"] == 45]
    waits = next(nr for nr, *_ in there if all(nr not in o["units"] for o in orders(notes, "raze")))
    left = [unit for unit in there if unit[0] != waits]
    assert at_it in [unit[0] for unit in left]
    world.buildings = his_houses(*HIS_CASTLE[1:])
    for tick in (2190, 2400):
        p.step(scene(tick, world, monks(1) + left))
    worth = run.raid.WORTH[19]
    assert (
        "Takt 2400: Ihre Meuchelmörder bisher: 6 zogen los, 1 sind gefallen. 1 Gebäude haben sie abgerissen. Das hat "
        "die Gegner rund %d Gold gekostet. Neben ihnen fielen 0 Arbeiter und 0 Kämpfer." % worth
    ) in said
    first, note = [event for event in notes.of("event") if event["name"] == "strikes"]
    assert (first["sent"], first["lost"], first["razed"], first["worth"]) == (6, 0, [], 0)
    assert (note["sent"], note["lost"], note["razed"], note["worth"]) == (6, 1, [[19, 1]], worth)
    ((enemy, took, lost, ticks),) = note["book"]
    assert enemy == 1 and note["killed"] == [0, 0]
    assert (
        0 < took <= run.raid.House(1, 1, 19, AT_HIS_GRANARY).razed and 0 < lost <= 60 and ticks > 0
    )


def test_she_raises_mounted_archers_and_has_a_name_for_everybody_she_can_raise():
    assert set(run.RECRUITS) >= set(run.army.PRICE)
    p, said, notes, bridge, world, locked = seated()
    p.council.wants_riders = lambda _s, _have: (1, 3, True)
    p.step(
        scene(
            3,
            world,
            archers(ARCHERS_HOME),
            peasants=2,
            gold=1000,
            buildings=dict(AFTER_OPENING),
            workers=STAFF,
        )
    )
    assert [sent["werbe"]["typ"] for sent in bridge.sent if "werbe" in sent] == [74, 74]
    assert sum("2 berittene Bogenschützen" in line for line in said) == 1
    # the gold of those for whom no peasant is there yet works until one is
    p.open_needs = [{"purpose": "harry", "missing": 9, "unit_type": 74}]
    rich = {"blind": True, "gold": 5000}
    kept = p.gold_to_spare(dict(rich, idle_peasants=0)) - p.gold_to_spare(
        dict(rich, idle_peasants=2)
    )
    assert kept == 2 * run.army.PRICE[74]


def test_every_part_of_her_army_in_which_something_can_go_wrong_has_a_name():
    source = (Path(run.__file__).parent / "brain" / "army.py").read_text(encoding="utf-8")
    parts = set(re.findall(r'self\._part\(\s*"([^"]+)"', source))
    assert {"host", "riders", "strike"} <= parts <= set(run.PARTS)


def test_she_raises_men_for_her_host_and_keeps_their_gold_when_they_bring_most():
    for first, pays in ((True, True), (True, False), (False, True)):
        p, said, notes, bridge, world, locked = seated()
        p.council.wants_host = lambda _s, _coming, first=first, pays=pays: (
            1,
            [(75, 5, 8)],
            first,
            pays,
        )
        p.step(
            scene(
                3,
                world,
                archers(ARCHERS_HOME),
                peasants=2,
                gold=1000,
                buildings=dict(AFTER_OPENING),
                workers=STAFF,
            )
        )
        assert p.host_first is (first and pays)
        p.open_needs = [{"purpose": "host", "missing": 5, "unit_type": 75}]
        rich = {"blind": True, "gold": 5000, "idle_peasants": 0}
        spare = p.gold_to_spare(rich, men=False) - p.gold_to_spare(rich)
        assert spare == (5 * run.army.PRICE[75] if first and pays else 0)
        if first and pays:
            (order,) = orders(notes, "recruit")
            assert (order["purpose"], order["unit_type"], order["because"]["against"]) == (
                "host",
                75,
                1,
            )
            assert any(
                "Zweck: das Heer gegen Platz 1, das zu Fuß angreift" in line for line in said
            )


def test_her_host_sets_out_she_says_so_once_and_tells_who_came_back():
    p, said, notes, bridge, world, locked = seated()
    host = run.army.host
    men = [(71 + i, 2, 75, *HOME) for i in range(12)]
    p.council.host.plan = host.Plan(
        1, {75: 12}, 900.0, 500.0, 3000.0
    )  # source: made up for this test
    p.council.host.wants = lambda *_told: None
    p.council.host._station = lambda *_told: (OTHER[0] - 40, OTHER[1])
    p.council.host._wins = lambda _s, men=None, enemy=None: True
    real = p.council.host.decide
    p.council.host.decide = lambda s, *more: real(dict(s, scene=lambda: None), *more)
    for tick in (2000, 2040):
        p.step(scene(tick, world, monks(1) + men))
    (sent,) = [event for event in notes.of("event") if event["name"] == "host_sent"]
    assert (sent["against"], sent["men"], sent["gold"], sent["lord"]) == (1, [[75, 12]], 900, 500)
    assert sum("Ihr Heer (12 arabische Schwertkämpfer) zieht" in line for line in said) == 1
    # Two living men who lagged behind were released from the marching band.
    p.council.host.band.men = p.council.host.band.men[2:]
    p.council.host._wins = lambda _s, men=None, enemy=None: False
    p.step(scene(2080, world, monks(1) + men[:7]))
    (home,) = [event for event in notes.of("event") if event["name"] == "host_home"]
    assert (home["sent"], home["lost"]) == (12, 5)
    assert any("7 von 12 leben noch" in line for line in said)


def test_her_mounted_archers_ride_out_she_says_so_once_and_reckons_up_at_the_end_of_a_month():
    p, said, notes, bridge, world, locked = seated()
    field = (OTHER[0] - 80, OTHER[1])
    mounted = [(71 + i, 2, 74, *HOME) for i in range(4)]
    farmers = [(900 + i, 1, 13, field[0] + i, field[1]) for i in range(6)]
    real = p.council.riders.decide
    p.council.riders.decide = lambda s, *more: real(dict(s, ground=list), *more)
    p.step(scene(2000, world, monks(1) + mounted + farmers))
    tile = p.council.riders.plan.spot.tile
    there = [(nr, 2, 74, *tile) for nr, *_ in mounted]
    lines = [line for line in said if "berittene Bogenschützen reiten nach (%d,%d)" % tile in line]
    assert len(lines) == 1 and "auf 6 Leute von Platz 1" in lines[0]
    p.step(scene(2030, world, monks(1) + there + farmers))
    shot = {o["target"] for o in orders(notes, "attack") if o["because"]["reason"] == "harries"}
    assert len(shot) == 4 and shot <= {nr for nr, *_ in farmers}
    left = [one for one in farmers if one[0] != min(shot)]
    p.step(scene(2060, world, monks(1) + there[:3] + left))
    p.step(scene(2400, world, monks(1) + there[:3] + left))
    (note,) = [event for event in notes.of("event") if event["name"] == "riders"]
    assert (note["killed"], note["lost"]) == ([1, 0], 1) and note["book"][0][0] == 1
    assert (
        sum("berittenen Bogenschützen bisher: Sie haben 1 Arbeiter" in line for line in said) == 1
    )


def test_a_worker_who_falls_beside_her_assassins_is_in_their_book():
    p, said, notes, bridge, world, locked = seated()
    there = before_his_castle(p, world)
    farmer = [(900, 1, 13, there[0][3], there[0][4])]
    p.step(scene(2000, world, monks(1) + there + farmer))
    p.step(scene(2100, world, monks(1) + there))
    assert p.council.strikes.takings.killed == {"workers": 1, "soldiers": 0}


def test_her_lines_about_guards_about_cover_and_about_nothing_left_to_do():
    p, said, notes, bridge, world, locked = seated()
    world.buildings = his_houses(*HIS_CASTLE)
    p.step(scene(3, world, monks(1) + assassins()))
    p.council.strikes.squads[0].route = [AT_HIS_GRANARY]
    there = assassins(at=AT_HIS_GRANARY)
    guard = [(801, 1, 72, AT_HIS_GRANARY[0] - 3, AT_HIS_GRANARY[1])]
    p.step(scene(2000, world, monks(1) + there + guard))
    line = "Takt 2000: 1 Meuchelmörder greift bei Platz 1 eine Wache an (Schleuderer)."
    assert line in said
    world.buildings = []
    bowman, inside = [(802, 1, ARCHER, *OTHER)], assassins(at=(OTHER[0] - 12, OTHER[1]))
    p.step(scene(2100, world, monks(1) + inside + bowman))
    # five of them had nothing to do beside the guard: that they go out of sight is said once for a castle
    line = " Meuchelmörder gehen bei Platz 1 in Deckung, bis die nächste Welle losgeht: "
    assert [text[:13] for text in said if line in text] == ["Takt 2000: 5 "]
    assert orders(notes, "move")[-1]["because"]["reason"] == "strike_leaves"
    # they stand there and he has nothing left: that is said once
    hidden = as_told(notes, inside)
    for tick in (4000, 4030, 4500):
        p.step(scene(tick, world, monks(1) + hidden))
    line = "Für ihre Meuchelmörder bei Platz 1 (6) lohnt sich keine Welle mehr. Sie bleiben dort in Deckung: "
    assert [text[:12] for text in said if line in text] == ["Takt 4000: F"]


@pytest.mark.parametrize("current_ai", [2, 13, 0])  # the Snake, Nizar, a human
def test_of_every_enemy_she_knows_the_assassins_she_has_seen_and_no_others(current_ai):
    p, said, notes, bridge, world, locked = seated()
    told = []
    p.lead = lambda view, picture: told.append(picture["his_assassins"][1])
    p.had = {run.army.ASSASSIN: 40}  # how many she raised herself says nothing about him
    x, y = HOME
    his = [(90 + n, 1, run.army.ASSASSIN, x + 5, y) for n in range(3)]
    far = [(95, 1, run.army.ASSASSIN, x + 5, y + 60)]  # nobody of hers sees this one
    for tick, there in ((3, far), (43, his + far)):
        now = scene(tick, world, monks(1) + there, buildings=HIS_POST)
        (him,) = [one for one in now["players"] if one["slot"] == 1]
        him["current_ai"] = current_ai
        p.step(now)
    assert [him.all for him in told] == [0, 3]


def test_his_assassins_she_has_seen_count_until_they_fall_before_her_soldiers():
    p, said, notes, bridge, world, locked = seated()
    seen = []
    p.lead = lambda view, picture: seen.append(picture["his_assassins"][1])
    x, y = HOME
    his = [(90 + n, 1, run.army.ASSASSIN, x + 5, y) for n in range(3)]
    away = [(90, 1, run.army.ASSASSIN, x + 5, y + 60)]
    looks = ((3, his), (43, his[:1] + his[2:]), (83, his[:1]), (123, away), (163, away))
    for tick, there in looks:
        p.step(scene(tick, world, monks(1) + there, buildings=HIS_POST))
    # one falls, then another; the last goes out of her sight and still counts
    assert [told.all for told in seen] == [3, 2, 1, 1, 1]


def test_who_is_at_his_castle_she_knows_as_soon_as_a_soldier_of_hers_stands_before_his_lord():
    p, *_ = seated()
    at, near = (270, 180), {71: (270 - run.army.strike.aims.SEES, 180)}
    seen = {"enemies": [2], "lord_tiles": {2: at}, "positions": near}
    seen["defence_kinds"] = {2: {run.army.ASSASSIN: 3}}

    def told(met, fell=0, **more):
        p.his_met, p.his_known = {2: met}, dict.fromkeys(range(met - fell), 2)
        return p.his_assassins(dict(seen, **more))[2]

    away = {"positions": {71: (0, 0)}}
    assert told(12, **away) == (12, 12)
    assert told(12) == (12, 3)
    # and later those three, and as many as she has met since
    assert told(12, **away) == (12, 3) and told(17, **away) == (17, 8)
    assert told(17, 11, **away) == (6, 6), "never more than she knows of at all"


def test_how_many_of_each_kind_have_come_she_counts_also_when_they_fall():
    p, said, notes, bridge, world, locked = seated()
    p.coming, p.shown = {73: 5}, {73: 4}
    p.step(scene(30, world, monks(1) + assassins(7)))
    assert p.had == {73: 3}
    p.coming = {73: 2}
    p.step(scene(60, world, monks(1) + assassins(2)))  # five have fallen, none has come
    p.step(scene(90, world, monks(1) + assassins(3)))
    assert p.had == {73: 4}


def test_of_the_swordsmen_beside_her_lord_she_speaks_when_he_needs_more_than_ever():
    p, said, notes, bridge, world, locked = seated()
    p.his_known = dict.fromkeys(range(900, 914), 1)
    swords = [(80 + i, 2, 75, HOME[0], HOME[1]) for i in range(14)]
    p.step(scene(30, world, swords, gold=900, buildings=HIS_POST))
    (line,) = [text for text in said if "neben ihren Lord" in text]
    _, number, men = p.pictured["lord_guard"]
    assert number == 14 and 0 < men < 14
    assert line == (
        "Takt 30: %d Schwertkämpfer stellen sich direkt neben ihren Lord, %d sollen es werden. Bei Platz 1 hat sie 14 "
        "Meuchelmörder gesehen, und die tauchen erst kurz vor ihr auf." % (men, men)
    )
    (told,) = [o for o in orders(notes, "move") if o["because"]["reason"] == "guards_lord"]
    assert len(told["units"]) == men
    # a few more than before: not worth a line. Half as many again are
    for tick, raised, lines in ((60, 15, 1), (90, 24, 2), (120, 24, 2)):
        p.his_known = dict.fromkeys(range(900, 900 + raised), 1)
        p.step(scene(tick, world, swords, gold=3000, buildings=HIS_POST))
        assert len([text for text in said if "neben ihren Lord" in text]) == lines
    assert p.pictured["lord_guard"][2] >= run.LOUDER * men


def test_her_line_about_the_guard_names_all_who_can_send_somebody():
    p, said, *_ = seated()
    own = {"act": "guard", "because": {"reason": "guards_lord"}, "mode": "guard", "units": [80]}
    two = {
        1: run.army.strike.aims.Unseen(3, 3),
        3: run.army.strike.aims.Unseen(3, 3),
    }
    none = {4: run.army.strike.aims.Unseen(0, 0), 5: run.army.strike.aims.Unseen(9, 9)}
    teams = {1: 7, 3: 7, 4: 7, 5: 8}
    p.announce(
        9, own, {"lord_guard": (1, 6, 1), "his_assassins": two | none, "teams": teams}, False
    )
    assert said[-1] == (
        "Takt 9: 1 Schwertkämpfer stellt sich direkt neben ihren Lord, 1 soll es werden. Bei Platz 1 und 3 hat "
        "sie 6 Meuchelmörder gesehen, und die tauchen erst kurz vor ihr auf."
    )


def standing_at(number, health, tile, fire=0, owner=2, kind="BT_APPLEFARM"):
    return [number, owner, TABLE[kind]["laufzeit"], tile[0], tile[1], health, fire]


def test_a_house_of_hers_that_loses_health_with_nobody_there_has_assassins_at_it():
    # probe 17 of 27.12.2026: single assassins took one farm after the other, and she did nothing
    p, *_ = seated()
    farm, other = (HOME[0] + 55, HOME[1]), (HOME[0] + 70, HOME[1])
    columns = ["number", "owner", "type", "x", "y", "health", "fire"]
    blow, tick = run.army.strike.assassin.BLOW, 1000

    def told(near, far, hostile=None, fire=0, after=40):
        nonlocal tick
        tick += after
        rows = [standing_at(45, near, farm, fire), standing_at(46, far, other)]
        rows.append(
            standing_at(47, tick, other, owner=1)
        )  # his own houses are none of her business
        seen = {"home": HOME, "hostile": hostile or {}}
        return p.struck_unseen(tick, seen, {"columns": columns, "rows": rows})

    assert told(900, 900) is None and told(900, 900) is None
    # a fire beside a house that does not burn takes a little off it: that is nobody's blow (the thirteenth checker)
    assert told(900, 900 + run.HEAT) is None and told(900, 900) is None
    assert told(900 + blow - 1, 900) is None and told(900 + blow - 1 - 2, 900) is None
    assert told(900, 900) is None, "less than a blow"
    # nor what an engine takes: no number of blows comes to that
    assert told(900 + 3 * blow + run.HEAT + 1, 900) is None and told(900, 900) is None
    assert told(900, 900 - blow) == (other, 1)
    # a second one at the farm nearer to her keep: both of them, and there her men go
    assert told(900 - blow, 900 - blow) == (farm, 2)
    # a blow and the heat of a fire together are a blow
    assert told(900 - blow, 900 - 2 * blow - run.HEAT, after=93) == (other, 1)
    assert told(900 - blow, 900 - blow) == (other, 1)
    # each strikes once in a round: the blows of the last one tell how many they are
    assert told(900 - 2 * blow, 900 - 2 * blow, after=93) == (farm, 2)
    # what burns, or has an enemy anybody sees before it, is somebody else's business
    assert told(100, 900 - 2 * blow, fire=1, after=93) is None
    assert told(100, 100, hostile={9: (other[0] + run.army.CLASH, other[1])}, after=93) is None
    assert told(100, 30, hostile={9: (other[0] + run.army.CLASH + 5, other[1])}) == (other, 1)


def test_a_farm_that_is_gone_without_a_fire_was_torn_down_and_she_remembers_where():
    # probe 34 of 27.12.2026: two blows fell a farm in 186 ticks, her looks were farther apart - 24 farms went, and of all their blows
    # she had seen one
    p, *_ = seated()
    farm, other, hut = ((HOME[0] + right, HOME[1]) for right in (30, 70, 34))
    columns = ["number", "owner", "type", "x", "y", "health", "fire"]
    blows = run.army.strike.assassin

    def told(tick, *rows, hostile=None):
        seen = {"home": HOME, "hostile": hostile or {}}
        return p.struck_unseen(tick, seen, {"columns": columns, "rows": list(rows)})

    near, far = standing_at(45, 100, farm), standing_at(46, 100, other)
    wood = standing_at(47, 100, hut, kind="BT_WOODCUTTERSHUT")
    assert told(1000, near, far, wood) is None and p.struck_at == []
    # both blows fell within one round: two men; within two rounds: one
    assert told(1000 + blows.ROUND, far, wood) == (farm, 2)
    assert told(5000, near, far, wood) is None
    assert told(5000 + 2 * blows.ROUND, far, wood) == (farm, 1)
    assert [tile for _tick, tile in p.struck_at] == [farm]
    # a hut goes when its trees are gone: that is her own doing. And what burnt down was no blow
    assert told(9000, near, far, wood) is None
    assert told(9000 + blows.ROUND, near, far) is None
    assert told(9400, standing_at(45, 60, farm, fire=1), far) is None
    assert told(9400 + blows.ROUND, far) is None
    # her men see somebody there: he is a band at her buildings, not a riddle
    assert told(9800, near, far) is None
    assert told(9800 + blows.ROUND, far, hostile={9: farm}) is None
    # two places at once: her men go to the nearer one, as many as those who are there take
    assert told(12000, near, far) is None and p.struck_at == []
    assert told(12000 + blows.ROUND) == (farm, 2)
    assert [tile for _tick, tile in p.struck_at] == [farm, other]


def test_she_says_once_a_match_what_her_lookouts_are_for():
    p, said, notes, bridge, world, locked = seated()
    order = {"mode": "guard", "units": [71, 72], "to": (1, 2), "verb": "move"}
    order["because"] = {"reason": "watches_farms", "place": 2}
    p.council.lookouts.at = {71: (1, 2), 72: (1, 2)}
    picture = {"army": {"melee": [71, 72], "ranged": [], "raiders": [81]}}
    said.clear()
    for tick in (5000, 5400):
        p.announce(tick, order, picture, True)
    assert said == [
        "Takt 5000: 2 Meuchelmörder warten bis zum nächsten Schlag draußen an ihren Plantagen und Werkstätten, zu zweit an "
        "einem Platz. Zweck: Fremde Meuchelmörder sieht sie nur, wenn jemand von ihr in der Nähe steht."
    ]
    # of a slave she says it, too, and nothing about pairs when he is alone out there
    p.council.scouts.at = {81: (5, 6)}
    p.announce(5500, dict(order, units=[81]), picture, True)
    assert said[1:] == [
        "Takt 5500: 1 Sklaven wartet bis zum nächsten Raubzug draußen an ihren Plantagen und Werkstätten. Zweck: Fremde "
        "Meuchelmörder sieht sie nur, wenn jemand von ihr in der Nähe steht."
    ]


def test_she_says_once_that_her_lord_goes_down_and_once_that_he_comes_back():
    p, said, notes, bridge, world, locked = seated()
    whole = run.army.FIGHT["health"][run.army.LORD]
    picture = {"lord_unit": {"health": whole * 3 / 4}}
    down, back = ({"because": {"reason": r, "place": 3}} for r in ("lord_fights", "lord_returns"))
    said.clear()
    for tick, order in ((5000, down), (5010, down), (5200, back)):
        p.lord_goes(tick, order, picture)
    assert said == [
        "Takt 5000: Ihr Lord geht selbst hinunter gegen die Kämpfer von Platz 3 an ihrer Burg. Er hat 75 Prozent seines "
        "Lebens. Nach ihrer Rechnung behält er mindestens die Hälfte, auch wenn es schlecht läuft.",
        "Takt 5200: Ihr Lord geht zurück auf den Bergfried. Er hat noch 75 Prozent seines Lebens.",
    ]


def test_her_lord_goes_with_the_word_for_the_lock_and_comes_back_like_a_click(monkeypatch):
    p, said, notes, bridge, world, locked = seated()
    given = []

    def order(orders):
        given.extend(orders)
        return [run.hands.Told("queued", (5, 6), 1) for _ in orders]

    monkeypatch.setattr(p.hands, "order", order)
    base = {"units": [7], "mode": "defend"}
    down = dict(base, verb="attack", target=11, lord=True)
    down["because"] = {"reason": "lord_fights", "place": 3}
    back = dict(base, verb="guard", at=(5, 6), first=True)
    back["because"] = {"reason": "lord_returns", "place": 2}
    p.hand_on(5000, [down, back], {7: (9, 9)})
    assert given == [([7], "lord", 11), ([7], "first", (5, 6))]


def test_what_her_lookouts_need_to_know_is_in_her_picture():
    p, said, notes, bridge, world, locked = seated()
    p.step(scene(3, world, monks(6), buildings=HIS_POST))
    told = []
    p.council.decide = lambda picture: told.append(picture) or []
    p.struck_at = [(4, (1, 2))]
    p.step(scene(4, world, monks(6), buildings=HIS_POST))
    (seen,) = told
    assert seen["mine"] == p.houses_were[0] and seen["struck_lately"] == [(1, 2)]
    assert set(seen["doors"]) >= set(seen["mine"]) or not seen["doors"]
    assert seen["posted"] == p.council.afield()


def test_her_men_go_to_the_farm_somebody_nobody_sees_tears_down_and_she_says_so():
    p, said, notes, bridge, world, locked = seated()
    farm = (HOME[0] + run.army.HOME_RADIUS + 15, HOME[1])
    p.struck_unseen = lambda *_told: (farm, 1)
    p.had = {run.army.ASSASSIN: 3}
    p.step(scene(3, world, monks(6), buildings=HIS_POST))
    (told,) = [o for o in orders(notes, "move") if o["because"]["reason"] == "unseen_at_home"]
    assert (told["mode"], told["because"]["place"], told["around"]) == ("defend", 1, list(farm))
    number = len(told["units"])
    assert 0 < number < 6
    assert (
        "Takt 3: Jemand reißt ihre Gebäude bei (%d,%d) ab, und niemand ist zu sehen: Das sind Meuchelmörder. %d "
        "Nahkämpfer %s hin, denn vor ihnen werden sie sichtbar."
        % (*farm, number, "geht" if number == 1 else "gehen")
    ) in said


def test_how_much_health_a_lord_has_goes_by_who_plays_him():
    human = run.army.FIGHT["health"][run.army.LORD]
    snake = view(3, entry=GONE, sits=(3, 2))
    assert run.Player.lords_full(snake) == {1: human, 2: human * 70 // 100}
    assert run.Player.rulers(snake) == {2: 2} and not run.Player.rulers(view(3))
    # a place that is hers by both writes was no computer player's any more when its lord appeared
    assert run.Player.lords_full(view(3)) == {1: human, 2: human}


def a_crew(**more):
    """What strike.py hands on of slaves who open a castle for her assassins (sappers.Sappers)."""
    lane = types.SimpleNamespace(tiles=[(9, 9), (10, 9)], ticks=203.6, lost=4.4)
    plan = types.SimpleNamespace(lost=7.2)
    return types.SimpleNamespace(**{"lane": lane, "plan": plan, "gather": (8, 5), **more})


@pytest.mark.parametrize(
    "how, units, line, name, more",
    [
        (
            "goes",
            [1, 2, 3],
            "3 Sklaven ziehen mit gegen Platz 1. Kein Weg führt dort zu seinem Lord, auch nicht über die Mauern, denn sein "
            "Burggraben hat keine Lücke. Sie warten bei (8,5) auf die Meuchelmörder und schütten dann eine Gasse von 2 "
            "Grabenfeldern zu. Dafür brauchen sie rund 204 Takte am Wasser, und etwa 7 von ihnen fallen dabei. Dahinter gehen "
            "die Meuchelmörder hinein.",
            "sappers_sent",
            {"gather": [8, 5], "lane": [[9, 9], [10, 9]], "ticks": 204, "fall": 7.2},
        ),
        (
            "begins",
            [1, 2, 3],
            "Die Meuchelmörder stehen bei Platz 1 in Deckung. 3 Sklaven gehen jetzt an seinen Burggraben und schütten 2 Felder "
            "zu. Dafür brauchen sie rund 204 Takte am Wasser, und etwa 4 von ihnen fallen dabei.",
            "sappers_begin",
            {"lane": [[9, 9], [10, 9]], "ticks": 204, "fall": 4.4},
        ),
        (
            "open",
            [1, 2],
            "Durch den Burggraben von Platz 1 führt jetzt eine Gasse, der Weg zu seinem Lord ist frei. Von den Sklaven leben "
            "noch 2.",
            "sappers_open",
            {},
        ),
        (
            "shut",
            [1],
            "Den Burggraben von Platz 1 bekommen ihre Sklaven nicht mehr zugeschüttet. Von ihnen lebt noch einer.",
            "sappers_shut",
            {},
        ),
        (
            "shut",
            [],
            "Den Burggraben von Platz 1 bekommen ihre Sklaven nicht mehr zugeschüttet. Von ihnen lebt keiner mehr.",
            "sappers_shut",
            {},
        ),
    ],
)
def test_what_becomes_of_the_slaves_who_open_a_castle_she_says_and_writes_down(
    how, units, line, name, more
):
    p, said, notes, *_ = seated()
    p.sappers_out(900, 1, how, units, a_crew())
    assert said == ["Takt 900: " + line]
    (told,) = [event for event in notes.of("event") if event["name"].startswith("sappers_")]
    kept = {key: told[key] for key in told if key not in ("kind", "tick")}
    assert kept == {"name": name, "units": units, "against": 1} | more


def test_she_says_so_when_the_bridge_leads_her_new_shooters_home_again(tmp_path):
    """On the laptop nobody noticed it until 01.01.2027: the order was sent, and the bridge took it for another one."""
    assert run.recruits_come_back(str(tmp_path)) is None, "no bridge there"
    bridge = tmp_path / "logik.lua"
    bridge.write_text('if laufDirekt and type(a.lauf) == "table" then', encoding="utf-8")
    assert "ai/hands/install.py" in run.recruits_come_back(str(tmp_path))
    bridge.write_text(
        'if laufDirekt and not a.wieKlick and type(a.lauf) == "table" then', encoding="utf-8"
    )
    assert run.recruits_come_back(str(tmp_path)) is None


@pytest.mark.parametrize(
    ("worth", "wanted"), [(0.0, 18), (0.2, 2)], ids=["nothing to build", "a workplace pays"]
)
def test_while_a_workplace_pays_only_one_archer_goes_up_each_of_her_towers(
    monkeypatch, worth, wanted
):
    """In probe 20270101T053743Z the 63 on her towers were the workers her town lacked while it grew fastest."""
    p, _said, _notes, _bridge, world, _locked = seated()
    asked = []
    monkeypatch.setattr(run.army, "needs", lambda s: asked.append(s["tower_posts"]) or [])
    monkeypatch.setattr(type(p), "worth_of_next", lambda *_: worth)
    p.tower_posts = [(100 + n, 100) for n in range(2 * run.bastion.CREW)]
    for tick in (3, 4, 5):
        p.step(scene(tick, world, recruits(2), gold=5000, peasants=10, buildings=POST))
    assert asked and asked[-1] == wanted


def test_only_with_a_bridge_that_knows_the_order_do_slaves_open_a_castle(tmp_path):
    assert not run.knows(str(tmp_path), run.hands.fills_moats), "no bridge there"
    (tmp_path / "logik.lua").write_text("-- a.graben", encoding="utf-8")
    assert not run.knows(str(tmp_path), run.hands.fills_moats)
    (tmp_path / "logik.lua").write_text('type(a.zuschuetten) == "table"', encoding="utf-8")
    assert run.knows(str(tmp_path), run.hands.fills_moats)
    for fills in (False, True):
        p, said, notes, bridge, world, locked = seated(fills=fills)
        seen = []
        p.lead = lambda view, picture, seen=seen: seen.append(picture)
        p.step(scene(3, world, slaves()))
        assert (seen[0]["fills"], seen[0]["spades"]) == (fills, [61, 62, 63, 64, 65, 66])


@pytest.mark.parametrize("more, fills", [("", False), (' type(a.zuschuetten) == "table"', True)])
def test_the_starter_looks_at_the_bridge_whether_slaves_can_fill_in_a_moat(
    monkeypatch, tmp_path, more, fills
):
    happened = starter_run(monkeypatch, tmp_path, [(view(1), 1)], bridge=BRIDGE + more)
    assert happened["fills"] is fills


def test_what_her_slaves_do_at_his_moat_is_said_at_once():
    p, said, notes, bridge, world, locked = seated(fills=True)
    strikes = p.council.strikes

    def decide(_s):
        strikes.lanes = [(1, "goes", [61, 62], a_crew())]
        return []

    strikes.decide = decide
    p.step(scene(3, world, monks(1) + slaves()))
    assert [told["units"] for told in notes.of("event") if told["name"] == "sappers_sent"] == [
        [61, 62]
    ]


def test_the_slaves_her_next_strike_waits_for_are_a_need_of_hers():
    p, said, notes, bridge, world, locked = seated(fills=True)
    p.council.strikes.wants_slaves = lambda picture: (1, 26, len(picture["spades"]))
    guard = archers(ARCHERS_HOME)
    more = {"gold": 1000, "buildings": dict(AFTER_OPENING), "workers": STAFF}
    p.step(scene(3, world, guard + slaves(), peasants=run.army.SPARE, **more))
    (need,) = [need for need in p.open_needs if need["purpose"] == "strike"]
    assert (need["unit_type"], need["missing"], need["what"]) == (71, 20, "moat")
    (line,) = [text for text in said if "Sklaven an" in text]
    assert "Zweck: Schlag gegen Platz 1, Ziel: sein Burggraben" in line


def test_where_her_slaves_fill_in_a_moat_she_looks_at_the_ground_at_every_look():
    p, said, notes, bridge, world, locked = seated(fills=True)
    world.buildings = his_houses((45, "BT_GRANARY", GRANARY_1))
    p.step(scene(3, world, monks(1) + slaves()))
    bridge.sent.clear()
    p.step(scene(4, world, monks(1) + slaves()))
    assert ways_asked(bridge) == []
    crew = types.SimpleNamespace(ground=((280, 290), (180, 199)), units=[61], waits=False)
    p.council.strikes.sappers[1] = crew
    p.council.strikes.decide = lambda s: []
    for tick in (5, 6):
        p.step(scene(tick, world, monks(1) + slaves()))
    assert ways_asked(bridge) == [{"x0": 280, "y0": 180, "x1": 290, "y1": 199}] * 2


def test_an_order_to_fill_in_a_moat_goes_to_the_bridge_with_its_tile():
    p, said, notes, bridge, world, locked = seated(fills=True)
    because = {"reason": "strike_fills", "tick": 3, "place": 1}
    order = {
        "verb": "fill",
        "to": (281, 190),
        "mode": "strike",
        "units": [61, 62],
        "because": because,
    }
    p.council.decide = lambda picture: [dict(order, because=dict(because))]
    p.step(scene(3, world, monks(1) + slaves()))
    assert {"einheiten": [61, 62], "zuschuetten": [281, 190]} in [
        command.get("angriff") for command in bridge.sent
    ]
    (noted,) = orders(notes, "fill")
    assert (noted["to"], noted["units"], noted["mode"]) == ([281, 190], [61, 62], "strike")
    # what her slaves do there sappers_out has said
    assert not [text for text in said if "strike_fills" in text]


def test_her_places_know_of_the_strikes_of_those_on_her_side(monkeypatch):
    p, said, notes, bridge, world, locked = seated()
    world.buildings = his_houses(*HIS_CASTLE)
    real = run.situation.read
    monkeypatch.setattr(run.situation, "read", lambda *told: dict(real(*told), allies=[4]))
    p.council.strikes.struck = lambda: {1: 3}
    at_him = {1: run.army.strike.Storming(3, 0.5, False, [(9, 9)])}
    p.fronts = {
        2: Front({1: 3}, {}, {}, {1: 7}),
        4: Front({1: 4, 6: 2}, {1: [((9, 9), 15000)]}, at_him, {1: 500}, {6: [(80, 2)]}),
    }
    # place 3 is an enemy, also when she plays it: what its men do she sees on the map and nowhere else
    p.fronts[3] = Front({1: 5}, {1: [((8, 8), 15000)]}, {6: at_him[1]}, {1: 9000}, {1: [(80, 5)]})
    p.lead = lambda view, picture: seen.append(picture)
    seen = []
    p.step(scene(3, world, monks(1)))
    ((picture),) = seen
    assert (picture["struck"], picture["beside"]) == ({1: 4, 6: 2}, {1: [((9, 9), 15000)]})
    assert (picture["stormed"], picture["out"]) == (at_him, {1: 7, 6: 2})
    assert (picture["wounds"], picture["comes"]) == ({1: 500}, {6: [(80, 2)]})
    assert picture["lords_full"] == run.Player.lords_full(view(3))
    p.unclaim()
    assert sorted(p.fronts) == [3, 4]


def test_when_a_strike_goes_wrong_she_says_so_once_and_leads_the_others_on():
    p, said, notes, bridge, world, locked = seated()

    def broken(_s):
        raise KeyError(4)

    p.council.strikes.decide = broken
    raider = [(801, 1, 75, HOME[0] + 6, HOME[1] + 6)]
    p.step(scene(3, world, monks(4) + raider))
    p.step(scene(40, world, monks(4) + raider))
    at = "test_run.py Zeile %d" % (broken.__code__.co_firstlineno + 1)
    line = (
        "Ihr Schlag ging nicht (KeyError: 4, %s). Alle anderen bekommen ihre Befehle weiter." % at
    )
    assert [text for text in said if "ging nicht" in text] == ["Takt 3: " + line]
    assert {o["mode"] for o in orders(notes, "attack")} == {"defend"}
    p.council.raids.decide = broken
    p.step(scene(80, world, monks(4) + raider + [(90, 2, 71, *HOME)]))
    assert "Takt 80: " + line.replace("Schlag", "Raubzug") in said


def test_a_raid_is_offered_without_the_houses_her_own_assassins_are_at(monkeypatch):
    real = run.situation.read
    monkeypatch.setattr(run.situation, "read", lambda *told: dict(real(*told), allies=[3]))
    p, said, notes, bridge, world, locked = seated()
    world.buildings = his_houses(*HIS_CASTLE)
    asked = []
    p.council.raids.offer = lambda s: asked.append(s["claimed"])
    p.council.strikes.claims = lambda: {45: 1.0}
    p.board = {2: {}, 3: {46: 0.5}}
    p.step(scene(3, world, monks(1), peasants=run.army.SPARE))
    assert asked and asked[0] == {45: 1.0, 46: 0.5}


def test_all_her_places_share_one_list_of_strikes():
    made = []

    def make(place, how, say):
        made.append(player(Bridge())[0])
        return made[-1]

    seats = run.Seats.__new__(run.Seats)
    seats.players, seats.make, seats.voice = {}, make, lambda place: None
    seats.board, seats.fronts, seats.roads, seats.press = {}, {}, run.roads.Roads(), None
    seats.seat(2, "told")
    seats.seat(3, "told")
    assert made[0].fronts is made[1].fronts is seats.fronts


# --- her economy by reckoning (Daniel 24.12.2026, 23:42: "Optimiere auf Wirtschaft ... kostenrechnen"; 25.12.2026:
# "eigentlich sollte es nicht wirklich nur 'annahmen' geben") ---

W = run.works
WORKED = {"2:3": 2, "2:19": 1, "2:32": 1}  # two huts, a granary and an apple farm of hers
AT_WORK = {"2:3": 2, "2:13": 1}  # their workers


def test_what_the_market_pays_and_what_lies_in_her_reach_is_read_from_the_game_and_said():
    world = World()
    world.resources = "x0=150 y0=130 x1=159 y1=131\nbbbb......\n......iiii\n"
    notes = Notes()
    bridge = Bridge()
    said = []
    p = run.Player(bridge, TABLE, world, said.append, journal=notes)
    for tick in (1, 2, 2):
        p.step(view(tick, entry=GONE if tick == 1 else 1))
    assert p.prices[W.IRON] == 23.0 and p.prices[W.WOOD] == 1.0 and p.prices[W.FRUIT] == 4.0
    assert p.price["BT_FLETCHER"] == {"wood": 20, "stone": 0, "iron": 0, "pitch": 0, "gold": 100}
    assert len(p.deposits["stone"]) == 4 and len(p.deposits["iron"]) == 4
    maps = [c["rohstoffkarte"] for c in bridge.sent if "rohstoffkarte" in c]
    asked = [square for square in maps if square["x1"]][-1]  # the others only read the trees anew
    reach = p.reach
    assert asked == {
        "x0": max(0, HOME[0] - reach),
        "y0": max(0, HOME[1] - reach),
        "x1": min(399, HOME[0] + reach),
        "y1": min(399, HOME[1] + reach),
    }
    assert [
        line for line in said if line.startswith("Marktpreise gelesen, Gold je Stück: Eisen 23")
    ]
    assert [line for line in said if "4 Felder Stein und 4 Felder Eisenerz" in line]
    # she has no month end of her own in this game yet, and says so
    assert [line for line in said if "noch keine Zahlen" in line]
    assert p.value(W.FRUIT) is None


def test_without_sale_prices_she_does_not_build():
    bridge = Bridge()
    bridge.prices = [0] * 25
    p, said = taken_over(bridge)
    p.step(view(3))
    assert bridge.builds() == []
    assert [line for line in said if "keine Verkaufspreise" in line]


def test_without_a_number_she_tries_each_chain_once_the_cheapest_first(monkeypatch):
    monkeypatch.setattr(run.works, "BOUGHT", ())  # as if she baked and brewed
    p, said, notes, bridge, world, locked = seated(known={})
    stands = dict(MARKET, **{"2:3": 1, "2:19": 1})
    plenty = {"wood": 50, "peasants": 1, "food": 50, **LATER}
    p.step(scene(3, world, buildings=stands, workers={"2:3": 1}, **plenty))
    assert kinds_built(bridge) == ["BT_APPLEFARM"]
    decision = notes.of("decision")[-1]
    assert (decision["purpose"], decision["because"]["chain"], decision["because"]["why"]) == (
        "trial",
        "fruit",
        "trial",
    )
    assert "worth" not in decision["because"]
    assert (
        "Zweck: Probe - sie hat noch keine Zahl, was ein Arbeiter mit Äpfeln bringt."
        in " ".join(said)
    )
    # the farm stands and has its farmer; nothing has come of it yet: the next chain, not a second farm
    farmed = dict(stands, **{"2:32": 1})
    shown(world, bridge)
    p.step(scene(4, world, buildings=farmed, workers={"2:3": 1, "2:13": 1}, **plenty))
    assert kinds_built(bridge) == ["BT_APPLEFARM", "BT_WHEATFARM"]
    # every chain she can pay stands once and waits for its first pile: the peasant stays at the fire
    tried = dict(farmed, **{"2:30": 1, "2:31": 1})
    busy = {"2:3": 1, "2:13": 1, "2:11": 1, "2:12": 1}
    shown(world, bridge)
    p.step(scene(5, world, buildings=dict(farmed, **{"2:30": 1}), workers=busy, **plenty))
    assert kinds_built(bridge)[-1] == "BT_HOPFARM"
    shown(world, bridge)
    p.step(scene(6, world, buildings=tried, workers=busy, **plenty))
    assert len(bridge.builds()) == 3


def test_with_gold_to_spare_a_workshop_comes_and_its_armoury_first():
    p, said, notes, bridge, world, locked = seated(known={})
    laid_out(p)
    tried = dict(MARKET, **{"2:3": 1, "2:19": 1, "2:32": 1, "2:30": 1, "2:31": 1})
    busy = {"2:3": 1, "2:13": 1, "2:11": 1, "2:12": 1}
    # its price, and beside it the houses and workplaces of those who come to her in a month
    price = 100 + run.PER_HEAD * run.COMERS
    rich = {"wood": 50, "peasants": 1, "food": 50, "gold": price}
    rich.update(LATER)
    guard = archers(ARCHERS_HOME)  # her guard is complete: her gold is not for fighters
    p.step(scene(3, world, guard, buildings=tried, workers=busy, **rich))
    # of the two workshops the one that leaves more at this place: a poleturner takes half the wood
    assert kinds_built(bridge) == ["BT_ARMORY", "BT_POLETURNER"]
    placed = [(b["x"], b["y"]) for b in bridge.builds()]
    assert placed == [p.shop_plan.store, max(p.shop_plan.ways)]
    # one gold short: neither it nor its armoury
    p, said, notes, bridge, world, locked = seated(known={})
    laid_out(p)
    p.step(scene(3, world, guard, buildings=tried, workers=busy, **dict(rich, gold=price - 1)))
    assert bridge.builds() == []
    # the fuller her fire, the fewer can come: at a full one nobody does, and the workshop is what they wait for
    for sit, come in ((run.FIRE - 5, 5), (run.FIRE, 0)):
        for gold, built in ((0, True), (-1, False)):
            p, said, notes, bridge, world, locked = seated(known={})
            laid_out(p)
            rich.update(peasants=sit, gold=100 + run.PER_HEAD * come + gold)
            p.step(scene(3, world, guard, buildings=tried, workers=busy, **rich))
            assert ("BT_POLETURNER" in kinds_built(bridge)) == built, (sit, gold)
    # and without ground laid out for them no workshop comes, whatever gold she has
    p, said, notes, bridge, world, locked = seated(known={})
    p.step(scene(3, world, guard, buildings=tried, workers=busy, **dict(rich, gold=5000)))
    assert bridge.builds() == []


POOR_CHAINS = dict.fromkeys(
    KNOWN, 1.0
)  # every chain brings one gold: her reckoning names none that costs gold
TURNER = {
    "wood": 50,
    "peasants": 1,
    "food": 500,
    **LATER,
}  # one free peasant, and wood for what he gets


def test_while_a_better_place_is_cleared_the_bare_one_has_to_hold_its_own():
    guard = archers(ARCHERS_HOME)
    # 16 tiles from the wood and from the armoury a man does not bring the price of his workshop back
    for way, comes in (((2, 1), True), ((16, 16), False)):
        p, said, notes, bridge, world, locked = seated(known=POOR_CHAINS)
        laid_out(p)
        best, bare = p.shop_plan.ways
        p.shop_plan.ways[bare] = way
        world.buildings = [(90, 2, 3, best[0], best[1], 0, 0)]  # a hut of hers on the best place
        p.step(scene(3, world, guard, buildings=ARMED, workers=SHOP_HANDS, gold=5000, **TURNER))
        assert p.to_clear == best and [
            c["abreissen"]["nr"] for c in bridge.sent if "abreissen" in c
        ] == [90]
        turners = [b for b in bridge.builds() if b["mapper"] == TABLE["BT_POLETURNER"]["mapper"]]
        assert [(b["x"], b["y"]) for b in turners] == [bare] * comes, way


def test_the_price_of_a_workshop_counts_beside_the_other_chains():
    # an apple farm costs wood alone, a poleturner 140 gold: of what his man brings, 5.8 a month pay for it
    guard = archers(ARCHERS_HOME)
    rich = dict(TURNER, gold=5000)
    for less, first in ((3.0, "BT_APPLEFARM"), (8.0, "BT_POLETURNER")):
        p, said, notes, bridge, world, locked = seated(known=POOR_CHAINS)
        laid_out(p)
        p.known = {**POOR_CHAINS, W.FRUIT: p.shop_gold(W.SPEARS, max(p.shop_plan.ways)) - less}
        p.step(scene(3, world, guard, buildings=ARMED, workers=SHOP_HANDS, **rich))
        assert kinds_built(bridge)[:1] == [first]


def test_the_price_of_every_building_counts_and_not_a_workshops_alone():
    # an iron mine seemed to cost nothing: beside it no workshop was ever built
    p, *_ = seated()
    crews = run.works.WORKS
    for code in (
        30,
        32,
        14,
    ):  # source: src/selfaware catalog of buildings - wheat farm, apple farm, poleturner
        if code in crews:
            each = p.price_of(code) / crews[code]["crew"]
            assert p.a_months_share(code) == pytest.approx(each / run.DURABLE_MONTHS) and each > 0


def test_what_the_next_man_brings_is_the_best_chain_less_the_price_of_its_building():
    guard, best = archers(ARCHERS_HOME), {}
    for more in (0.0, 5.0):  # source: made up for these tests
        p, said, notes, bridge, world, locked = seated(known=POOR_CHAINS)
        laid_out(p)
        p.known = {**POOR_CHAINS, W.FRUIT: 20.0 + more}  # source: made up for these tests
        p.step(
            scene(3, world, guard, buildings=ARMED, workers=SHOP_HANDS, **dict(TURNER, gold=5000))
        )
        assert 0 < p.next_brings < 20.0 + more
        best[more] = p.next_brings, p.elsewhere
    assert best[5.0][0] - best[0.0][0] == pytest.approx(5.0)
    # the wood of the building is still in what she compares with: who asks takes it off himself
    net, (kept, wood) = best[0.0]
    assert wood > 0 and kept > net


def test_the_wood_her_makers_take_in_a_week_is_not_built_with():
    # at 4 to 20 of 100 looks her poleturners found none: her builds had taken every piece (26.12.2026)
    p, said, notes, bridge, world, locked = seated()
    fletchers(world, 12)
    p.shop_ways = {(at[3], at[4]): (1, 1) for at in world.buildings}
    castle = {"buildings": dict(ARMED, **{"2:12": 12}), "workers": {"2:3": 1, "2:4": 12}}
    castle.update(peasants=1, food=500, gold=run.army.GOLD_RESERVE, **LATER)
    p.step(scene(3, world, KEEPERS, wood=0, **castle))
    week, farm = p.shop_wood(run.economy.WEEK_TICKS), COSTS[32]
    assert week >= farm
    p.step(scene(4, world, KEEPERS, wood=week, **castle))
    assert kinds_built(bridge) == []
    p.step(scene(5, world, KEEPERS, wood=week + farm, **castle))
    assert kinds_built(bridge)


def test_the_wood_her_makers_take_in_a_month_is_not_sold():
    p, said, notes, bridge, world, locked = seated()
    fletchers(world)
    quiet = {"population": 30, "housing": 42, "workers": STAFF, "peasants": 0}
    quiet["buildings"] = dict(AFTER_OPENING, **{"2:12": 2})
    p.shop_ways = {(at[3], at[4]): (1, 1) for at in world.buildings}
    p.wood_most = kept = max(COSTS.values())
    p.step(scene(3, world, wood=0, **quiet))
    takes = p.shop_wood(MONTH)
    assert takes >= 3
    enough = next(n for n in range(kept, 500) if n - run.economy.lot(n) >= kept + takes)
    p.step(scene(4, world, wood=enough - 1, **quiet))
    assert bridge.sales() == []
    p.step(scene(5, world, wood=enough, **quiet))
    assert bridge.sales() == [WOOD]


def shops_at_work(known=None):
    """A castle of twelve fletchers that builds nothing now; (player, its scene, the wood they take in a week, in a month)."""
    p, said, notes, bridge, world, locked = seated()
    fletchers(world, 12)
    p.shop_ways = {(at[3], at[4]): (1, 1) for at in world.buildings}
    castle = {"buildings": dict(ARMED, **{"2:12": 12}), "workers": {"2:3": 1, "2:4": 12}}
    castle.update(peasants=0, food=500, gold=5000, **LATER)
    p.step(scene(3, world, KEEPERS, wood=400, **castle))
    bridge.sent.clear()
    takes = [p.shop_wood(ticks) for ticks in (run.economy.WEEK_TICKS, MONTH)]
    return p, said, notes, bridge, world, castle, *takes


def test_when_her_workshops_run_out_of_wood_she_buys_what_they_take_in_a_month():
    # probe 2 of 31.12.2026: no tree was left, and 70 workshops stood still beside more than 160000 gold
    p, said, notes, bridge, world, castle, week, month = shops_at_work()
    p.step(scene(4, world, KEEPERS, wood=week, **castle))
    assert bridge.buys() == []  # that lasts them a week
    p.step(scene(5, world, KEEPERS, wood=week - 1, **castle))
    lots = -(-(month - week + 1) // 5)
    assert bridge.buys() == [W.WOOD] * lots
    (told,) = orders(notes, "buy")
    assert (told["number"], told["purpose"]) == (5 * lots, "income")
    assert told["because"] == {"stock": week - 1, "takes": month, "gold": 5000}
    assert any("Ihre Werkstätten holen im Monat %d Stück" % month in line for line in said)
    # on its way: no second purchase; come and used up: the next one
    p.step(scene(6, world, KEEPERS, wood=week - 1, **castle))
    assert len(bridge.buys()) == lots
    p.step(scene(7, world, KEEPERS, wood=month, **castle))
    p.step(scene(8, world, KEEPERS, wood=0, **castle))
    assert len(bridge.buys()) == lots + -(-month // 5)


@pytest.mark.parametrize(
    "why_not, change, prices",
    [
        ("her gold is for her reserve", {"gold": run.army.GOLD_RESERVE + 19}, {}),
        ("no market", {"buildings": None}, {}),
        ("a round leaves nothing with its wood bought", {}, {W.WOOD: 30}),
    ],
)
def test_she_buys_no_wood_for_her_workshops_where_it_does_not_pay(why_not, change, prices):
    p, said, notes, bridge, world, castle, week, month = shops_at_work()
    p.buying = {**p.buying, **prices}
    if "buildings" in change:
        market = "2:%d" % run.economy.MARKET_TYPE
        change = {"buildings": {k: n for k, n in castle["buildings"].items() if k != market}}
    p.step(scene(4, world, KEEPERS, wood=0, **{**castle, **change}))
    assert bridge.buys() == [], why_not


def test_wood_is_bought_for_no_more_workshops_than_have_a_place():
    p, said, notes, bridge, world, locked = seated(known=POOR_CHAINS)
    laid_out(p)
    guard = archers(ARCHERS_HOME)
    rich = dict(TURNER, gold=200000, wood=0, peasants=20)
    p.step(scene(3, world, guard, buildings=ARMED, workers=SHOP_HANDS, **rich))
    named = [
        told["because"]["buildings"]
        for told in orders(notes, "buy")
        if "buildings" in told["because"]
    ]
    shops = [n for counts in named for code, n in counts.items() if code in run.WORKSHOPS]
    assert shops and sum(shops) <= len(p.shop_plan.ways)


def test_at_the_end_of_a_month_she_counts_what_a_worker_of_each_chain_brought():
    castle = {"buildings": WORKED, "workers": AT_WORK}
    p, said, notes, bridge, world, locked = seated(known={}, first=castle)
    quiet = dict(castle, peasants=0)
    p.step(
        scene(MONTH + 1, world, wood=10, food=20, **quiet)
    )  # the month she came in ends: nothing to say of it
    assert notes.of("month") == [] and p.value(W.FRUIT) is None
    p.step(scene(MONTH + 100, world, wood=22, food=23, **quiet))  # 12 wood and 3 apples came in
    p.step(
        scene(MONTH + 200, world, wood=5, food=26, **quiet)
    )  # wood was spent: that takes nothing from the count
    p.step(scene(MONTH + 300, world, wood=17, food=26, **quiet))
    del said[:]
    p.step(scene(2 * MONTH + 1, world, wood=17, food=26, **quiet))
    assert notes.of("month") == [
        {
            "tick": 2 * MONTH + 1,
            "index": 2,
            "made": {"wood": 24, "fruit": 6},
            "people": {"wood": 2.0, "fruit": 1.0},
            "worth": {"wood": 12.0, "fruit": 24.0},
        }
    ]
    assert (p.value(W.WOOD), p.value(W.FRUIT)) == (12.0, 24.0)
    assert said[0] == (
        "Takt %d: Monatsabschluss. Ein Arbeiter brachte im letzten Monat: Äpfel 24 Gold, Holz 12 Gold."
        % (2 * MONTH + 1)
    )
    # the next month: the mean of the months she has counted
    p.step(scene(2 * MONTH + 100, world, wood=17, food=38, **quiet))
    p.step(scene(3 * MONTH + 1, world, wood=17, food=38, **quiet))
    assert (p.value(W.WOOD), p.value(W.FRUIT)) == (6.0, 36.0)


def test_a_chain_counts_only_from_the_first_month_in_which_its_ware_came_in():
    # a wheat farm whose first corn still grows is not a chain that brings nothing: it stays without a number
    castle = {"buildings": dict(WORKED, **{"2:30": 1}), "workers": dict(AT_WORK, **{"2:11": 1})}
    p, said, notes, bridge, world, locked = seated(known={}, first=castle)
    quiet = dict(castle, peasants=0)
    p.step(scene(MONTH + 1, world, food=20, **quiet))
    p.step(scene(MONTH + 100, world, food=23, **quiet))
    p.step(scene(2 * MONTH + 1, world, food=23, **quiet))
    assert p.value(W.FRUIT) == 12.0 and p.value(W.BREAD) is None and p.value(W.WOOD) is None
    assert "bread" not in notes.of("month")[0]["worth"]


def test_her_month_ends_are_her_experience_in_the_next_match(tmp_path):
    path = str(tmp_path / "matches" / "worths.jsonl")
    books = run.BOOKS
    run.remember(
        path, {"game": "vanilla:1", "books": books, "worth": {"fruit": 24.0, "wood": 12.0}}
    )
    run.remember(path, {"game": "vanilla:1", "books": books, "worth": {"fruit": 36.0}})
    # another game, another balance
    run.remember(path, {"game": "liga:2", "books": books, "worth": {"fruit": 999.0}})
    # a month end written down with other books - from before her stockpile grew - says nothing to her now
    run.remember(path, {"game": "vanilla:1", "worth": {"fruit": 500.0, "ale": 0.6}})
    run.remember(path, {"game": "vanilla:1", "books": books - 1, "worth": {"fruit": 500.0}})
    with open(path, "a", encoding="utf-8") as lines:
        lines.write(
            '{"game": "vanilla:1", "worth": {"fru'
        )  # a program that was closed in the middle of a line
    assert run.experience(path, "vanilla:1") == ({W.FRUIT: 30.0, W.WOOD: 12.0}, 2)
    assert run.experience(str(tmp_path / "none.jsonl"), "vanilla:1") == ({}, 0)
    assert run.experience(None, "vanilla:1") == ({}, 0)
    run.remember(None, {"game": "x"})  # a Player without a file: nothing happens
    # she comes into a match knowing it, and what she is told beside it stays
    world, said, notes = World(), [], Notes()
    told = {W.IRON: 50.0, W.FRUIT: 1.0}
    more = {"journal": notes, "experience": path, "game_key": "vanilla:1", "known": told}
    p = run.Player(Bridge(), TABLE, world, said.append, **more)
    for tick in (1, 2, 2):
        p.step(view(tick, entry=GONE if tick == 1 else 1))
    assert p.known == {W.FRUIT: 30.0, W.WOOD: 12.0, W.IRON: 50.0}
    assert (
        "Aus 2 Monaten früherer Partien weiß sie, was ein Arbeiter im Monat bringt: Eisen 50 Gold, Äpfel 30 Gold, "
        "Holz 12 Gold."
    ) in said
    # and the month ends of this match go into the same file, for the next one
    castle = {"buildings": WORKED, "workers": AT_WORK, "peasants": 0}
    p.step(scene(MONTH + 1, world, food=20, **castle))
    p.step(scene(MONTH + 100, world, food=30, **castle))
    p.step(scene(2 * MONTH + 1, world, food=30, **castle))
    assert run.experience(path, "vanilla:1") == ({W.FRUIT: (24 + 36 + 40) / 3, W.WOOD: 12.0}, 3)


STONE_AT, ORE_AT = (HOME[0] + 20, HOME[1] - 5), (HOME[0] + 26, HOME[1] - 4)


def with_deposits(world):
    """Four tiles of stone and four of iron ore north-east of her keep, as the bridge's resource map."""
    head = "x0=%d y0=%d x1=%d y1=%d\n" % (
        STONE_AT[0],
        STONE_AT[1],
        STONE_AT[0] + 9,
        STONE_AT[1] + 1,
    )
    world.resources = head + "bbbb......\n......iiii\n"
    return world


def test_a_quarry_goes_to_the_stone_its_ox_tethers_to_the_quarry_and_an_iron_mine_to_the_ore():
    best = {**KNOWN, W.STONE: 90.0, W.IRON: 80.0}
    p, said, notes, bridge, world, locked = seated(world=with_deposits(World()), known=best)
    stands = dict(MARKET, **{"2:3": 1, "2:19": 1})
    plenty = {"wood": 50, "peasants": 1, "food": 50, **LATER}
    quarry, tether, mine = (TABLE[code] for code in ("BT_QUARRY", "BT_OXTETHER", "BT_IRONMINE"))
    p.step(scene(3, world, monks(1), buildings=stands, workers={"2:3": 1}, **plenty))
    assert searched(bridge, quarry) == [STONE_AT]
    assert "Stein zum Verkauf - ein Arbeiter dieser Kette bringt 90 Gold im Monat" in said[1]
    # the quarry stands: two ox tethers at it before anything else of that chain
    at = (STONE_AT[0] + 1, STONE_AT[1])
    world.buildings = [(50, 2, quarry["laufzeit"], at[0], at[1], 0, 0)]
    cut = dict(stands, **{"2:20": 1})
    p.step(scene(4, world, monks(1), buildings=cut, workers={"2:3": 1, "2:7": 3}, **plenty))
    assert searched(bridge, tether) == [at]
    # with its two tethers the chain is known to bring less than iron now: the mine at the ore
    p.known[W.STONE] = 70.0
    full = dict(cut, **{"2:4": 2})
    shown(world, bridge)
    p.step(
        scene(5, world, monks(1), buildings=full, workers={"2:3": 1, "2:7": 3, "2:8": 2}, **plenty)
    )
    assert set(searched(bridge, mine)) == {ORE_AT}


def at_her_quarry(stones, tethers, quarries=1, free=40, peasants=1):
    """The bridge with what she orders next, with stone as her best chain: her quarries stand, so many stones lie on the
    pile of the first one, and these ox tethers."""
    best = {**KNOWN, W.STONE: 90.0, W.IRON: 1.0}
    p, said, notes, bridge, world, locked = seated(world=with_deposits(World()), known=best)
    bridge.free = free
    cut, bound = TABLE["BT_QUARRY"]["laufzeit"], TABLE["BT_OXTETHER"]["laufzeit"]
    world.buildings = [(50 + i, 2, cut, 160 + 20 * i, 130, 0, 0) for i in range(quarries)]
    world.buildings += [(60 + i, 2, bound, x, y, 0, 0) for i, (x, y) in enumerate(tethers)]
    world.heaps = [(70 + i, 2, 167 + 20 * i, 132, stones if i == 0 else 0) for i in range(quarries)]
    world.parts = [(80 + i, 2, 143 + 3 * (i % 2), 135 + 3 * (i // 2), 0, 0, 0) for i in range(4)]
    stands = dict(MARKET, **{"2:3": 1, "2:19": 1, "2:20": quarries, "2:4": len(tethers)})
    workers = {"2:3": 1, "2:7": 3 * quarries, "2:8": len(tethers)}
    # a view for her to see them, and one with a peasant for the next building
    p.step(
        scene(
            3,
            world,
            monks(1),
            buildings=stands,
            workers=workers,
            wood=50,
            peasants=peasants,
            food=50,
            **LATER,
        )
    )
    return bridge


def first_order(bridge):
    """(what she orders first, the tile she looks for its place around)."""
    kind = kinds_built(bridge)[0]
    return kind, searched(bridge, TABLE[kind])[0]


@pytest.mark.parametrize(
    "stones, tethers, quarries, ordered, around",
    [
        # until 25.12.2026 a tether stood at the quarry's corner, 3 to 10 tiles from the pile its man walks to
        (0, [], 1, "BT_OXTETHER", (167, 132)),
        # one is there and fetches everything: the chain goes on with its next quarry
        (11, [(169, 132)], 1, "BT_QUARRY", STONE_AT),
        # a whole load waits on the pile: a second one
        (12, [(169, 132)], 1, "BT_OXTETHER", (167, 132)),
        (23, [(169, 132), (165, 132)], 1, "BT_QUARRY", STONE_AT),
        # two loads wait though it has two: a third, and no fourth
        (24, [(169, 132), (165, 132)], 1, "BT_OXTETHER", (167, 132)),
        (90, [(169, 132), (165, 132), (169, 134)], 1, "BT_QUARRY", STONE_AT),
        # the pile of her second quarry has none yet, though the first has two
        (0, [(169, 132), (165, 132)], 2, "BT_OXTETHER", (187, 132)),
        # there was no free ground at that pile, and all of them came to stand at the first: no fifth one
        (0, [(169, 132), (165, 132), (169, 134), (165, 134)], 2, "BT_QUARRY", STONE_AT),
    ],
)
def test_an_ox_tether_goes_to_the_stone_pile_and_a_second_only_when_a_load_waits(
    stones, tethers, quarries, ordered, around
):
    assert first_order(at_her_quarry(stones, tethers, quarries)) == (ordered, around)


def test_there_is_no_more_than_one_ox_tether_a_quarry_beyond_the_two_it_takes():
    # two loads wait on the first pile; five of hers stand there, then six
    there = [(169, 132), (165, 132), (189, 132), (185, 132), (189, 134)]
    assert first_order(at_her_quarry(24, there, quarries=2)) == ("BT_OXTETHER", (167, 132))
    assert first_order(at_her_quarry(24, there + [(185, 134)], quarries=2))[0] == "BT_QUARRY"


def test_two_stone_piles_get_their_ox_tethers_in_one_go_each_its_own():
    bridge = at_her_quarry(0, [], quarries=2, peasants=2)
    assert kinds_built(bridge) == ["BT_OXTETHER"] * 2
    assert searched(bridge, TABLE["BT_OXTETHER"]) == [(167, 132), (187, 132)]


def test_no_ox_tether_goes_to_an_old_quarry_while_a_new_one_is_on_order():
    # the new one's stone pile shows only when it stands: until then her other peasants go elsewhere
    bridge = at_her_quarry(23, [(169, 132), (165, 132)], peasants=5)
    kinds = kinds_built(bridge)
    assert kinds[0] == "BT_QUARRY" and len(kinds) > 1 and "BT_OXTETHER" not in kinds


def test_without_ground_for_an_ox_tether_no_further_quarry_is_built_either():
    # what a quarry cuts lies on its pile until an ox fetches it
    nowhere = {TABLE["BT_OXTETHER"]["mapper"]: 0}
    assert first_order(at_her_quarry(0, [], free=nowhere))[0] not in ("BT_OXTETHER", "BT_QUARRY")


def test_stone_and_ore_are_looked_for_from_her_stockpile_not_from_her_keep():
    p, said, notes, bridge, world, locked = seated(world=with_deposits(World()))
    p.step(scene(3, world, monks(1)))
    near_her_keep, near_her_stockpile = (HOME[0] + 5, HOME[1]), (HOME[0] + 40, HOME[1])
    p.deposits = dict.fromkeys(("stone", "iron"), [near_her_keep, near_her_stockpile])
    p.depot_at = (HOME[0] + 35, HOME[1])
    assert p.site("BT_QUARRY") == p.site("BT_IRONMINE") == near_her_stockpile


def test_without_stone_and_ore_in_her_reach_she_builds_neither_quarry_nor_mine():
    best = {**KNOWN, W.STONE: 90.0, W.IRON: 80.0}
    p, said, notes, bridge, world, locked = seated(known=best)
    p.step(scene(3, world, wood=50, peasants=1, food=50, **settled()))
    assert kinds_built(bridge) == ["BT_APPLEFARM"]


def test_a_farm_keeps_off_stone_and_iron_ore():
    # shc-lexicon map_rules.json: placing a farm turns the free ground around it into scrub, and iron and boulders
    # there are gone
    world = World()
    stone_x = HOME[0] + 12
    world.resources = "x0=%d y0=%d x1=%d y1=%d\nb\n" % (stone_x, HOME[1], stone_x, HOME[1])
    p, said, notes, bridge, world, locked = seated(world=world)
    p.step(scene(3, world, wood=5, **settled({"2:32": 0}, {"2:13": 0})))
    farm = bridge.builds()[0]
    size = FARM["b"]
    assert farm["mapper"] == FARM["mapper"]
    # the stand-in offers places in a row east of her keep: the first whose surroundings hold no stone
    assert farm["x"] == stone_x + size + 1 and farm["y"] == HOME[1]


def test_iron_and_stone_she_has_no_use_for_are_sold_and_a_sale_takes_more_from_a_big_stock():
    p, said, notes, bridge, world, locked = seated()
    p.no_close_ring = True  # else the stone for the ring around her keep stays (next test)
    stock = {W.IRON: 7, W.STONE: 60, W.BOWS: 4}
    p.step(scene(3, world, buildings=MARKET, wares=stock))
    assert sorted(bridge.sales()) == [W.STONE, W.IRON, W.BOWS]
    sold = {o["ware"]: o["number"] for o in orders(notes, "sell")}
    # from a stock of 50 on a sale takes ten pieces, and of fewer than five all of them
    assert sold == {W.IRON: 5, W.STONE: 10, W.BOWS: 4}
    assert [
        line for line in said if "was sie an Eisen nicht braucht (Vorrat 7, sie behält 0)" in line
    ]
    # the eye still shows the same stock: the sale is not off it yet, no second one
    p.step(scene(4, world, buildings=MARKET, wares=stock))
    assert len(bridge.sales()) == 3
    p.step(scene(5, world, buildings=MARKET, wares={W.IRON: 2, W.STONE: 50}))
    assert sorted(bridge.sales()) == [W.STONE, W.STONE, W.IRON, W.IRON, W.BOWS]
    # the second checker's P14: a stock that came back to the number of her last sale stopped her sales for good
    p.step(scene(6, world, buildings=MARKET, wares={W.STONE: 55}))
    p.step(scene(7, world, buildings=MARKET, wares={W.STONE: 50}))
    assert bridge.sales().count(W.STONE) == 4


def test_she_buys_the_wood_her_next_building_lacks_with_gold_she_can_spare():
    # team probe 16 (25.12.2026): 2300 gold lay unused at tick 5000 while she had 0 to 9 wood, and a woodcutter 32 tiles
    # from her stockpile brought one load in about 4000 ticks
    p, said, notes, bridge, world, locked = seated()
    stands = dict(MARKET, **{"2:3": 1, "2:19": 1})
    idle = {"peasants": 1, "food": 50, "workers": {"2:3": 1}, "buildings": stands, **LATER}
    spare = run.army.GOLD_RESERVE + 20  # a lot of wood costs 20 gold
    guard = archers(ARCHERS_HOME)  # her guard is complete: no need for fighters takes her gold
    p.step(scene(3, world, guard, wood=2, gold=spare, **idle))  # an apple farm costs 5: three short
    assert bridge.buys() == [W.WOOD] and bridge.builds() == []
    told = orders(notes, "buy")[0]
    assert (told["ware"], told["number"], told["purpose"], told["because"]["short"]) == (
        W.WOOD,
        5,
        "wood",
        3,
    )
    assert (
        "Takt 3: kauft 5 Holz am Markt (4 Gold das Stück): Für Apfelplantage fehlen ihr 3 Holz"
        in said[1]
    )
    # the eye still shows the same wood and gold: the lot is not in her store yet, no second one
    p.step(scene(4, world, guard, wood=2, gold=spare, **idle))
    assert len(bridge.buys()) == 1
    # it has come: she builds, and buys nothing more
    p.step(scene(5, world, guard, wood=7, gold=spare - 20, **idle))
    assert kinds_built(bridge) == ["BT_APPLEFARM"] and len(bridge.buys()) == 1


@pytest.mark.parametrize(
    "why_not, change",
    [
        ("one gold short of a lot beyond her reserve", {"gold": run.army.GOLD_RESERVE + 19}),
        ("no market", {"buildings": {"2:3": 1, "2:19": 1}}),
        ("nobody is free and her houses have room: she wants no building", {"peasants": 0}),
    ],
)
def test_she_buys_no_wood_she_cannot_spare_the_gold_for_or_has_no_use_for(why_not, change):
    p, said, notes, bridge, world, locked = seated()
    stands = dict(MARKET, **{"2:3": 1, "2:19": 1})
    castle = {
        "peasants": 1,
        "food": 50,
        "workers": {"2:3": 1},
        "buildings": stands,
        "wood": 2,
        **LATER,
    }
    castle["gold"] = run.army.GOLD_RESERVE + 20
    castle.update(change)
    p.step(scene(castle.pop("tick", 3), world, archers(ARCHERS_HOME), **castle))
    assert bridge.buys() == [], why_not


def test_wood_is_bought_for_a_workplace_only_when_its_workers_bring_the_gold_back_in_time():
    # an iron mine of 20 wood costs 80 gold at the market; with a worth of 1 gold a month for each of its two workers
    # that does not come back within a game year, with 60 it does
    world = with_deposits(World())
    stands = dict(MARKET, **{"2:3": 1, "2:19": 1})
    idle = {
        "peasants": 1,
        "food": 50,
        "workers": {"2:3": 1},
        "buildings": stands,
        "wood": 2,
        **LATER,
    }
    rich = run.army.GOLD_RESERVE + 500
    poor_mine = {
        **KNOWN,
        W.IRON: 1.0,
        W.FRUIT: 0.9,
        W.WOOD: 0.8,
        W.STONE: 0.5,
        W.BREAD: 0.4,
        W.ALE: 0.3,
    }
    p, said, notes, bridge, world, locked = seated(world=world, known=poor_mine)
    p.step(scene(3, world, monks(1) + archers(ARCHERS_HOME), gold=rich, **idle))
    assert bridge.buys() == []
    good_mine = {**KNOWN, W.IRON: 60.0}
    p, said, notes, bridge, world, locked = seated(world=with_deposits(World()), known=good_mine)
    p.step(scene(3, world, monks(1) + archers(ARCHERS_HOME), gold=rich, **idle))
    # every lot the mine lacks at once: 18 pieces are four lots of five (team probe 19, 25.12.2026 - lot by lot her
    # poleturners took the wood from her stockpile before it came together)
    assert bridge.buys() == [W.WOOD] * 4
    assert orders(notes, "buy")[0]["number"] == 20
    # the trial of a chain she has no number for is bought for too: she wants to know, and her gold lies idle
    ore = with_deposits(World())
    p, said, notes, bridge, world, locked = seated(world=ore, known={W.WOOD: 1.0, W.FRUIT: 12.8})
    farmed = dict(idle, buildings=dict(stands, **{"2:32": 1}), workers={"2:3": 1, "2:13": 1})
    p.step(scene(3, world, archers(ARCHERS_HOME), gold=rich, **farmed))
    # of the chains she has no number for the one whose ware sells dearest: iron
    assert bridge.buys() == [W.WOOD] * 4
    assert "Für Eisenmine fehlen ihr 18 Holz" in said[1] and "Zweck: Probe" in said[1]


def test_her_woodcutters_wood_is_counted_from_her_books_and_bought_wood_is_no_harvest():
    # between two of her views a load comes in and she builds with a part of it: her stock shows the difference
    # only. Her books know better - what the stock grew by and what she built with and sold, less what she bought
    castle = {"buildings": dict(MARKET, **WORKED), "workers": AT_WORK}
    p, said, notes, bridge, world, locked = seated(known={}, first=castle)
    quiet = dict(castle, peasants=0, **LATER)
    p.step(scene(MONTH + 1, world, wood=10, food=20, **quiet))
    p.bought[W.WOOD] = 5  # she bought a lot in this month
    p.wood_built = 12  # and built with twelve pieces
    # 18 came from a woodcutter and 5 from the market, 12 went into a building: 11 more than before
    p.step(scene(MONTH + 100, world, wood=21, food=20, **quiet))
    p.step(scene(2 * MONTH + 1, world, wood=21, food=20, **quiet))
    month = notes.of("month")[0]
    assert month["made"]["wood"] == 18
    # two woodcutters, at the price the market pays for wood: what it costs her there is her reckoning's business
    assert month["worth"]["wood"] == 18 * p.prices[W.WOOD] / 2
    assert p.bought == {}  # the next month begins


def test_what_she_saw_come_in_counts_when_her_books_show_less():
    # her workshops take wood unseen: then the books fall short, and the pieces she saw come in are the better count
    castle = {"buildings": dict(MARKET, **WORKED), "workers": AT_WORK}
    p, said, notes, bridge, world, locked = seated(known={}, first=castle)
    quiet = dict(castle, peasants=0, **LATER)
    p.step(scene(MONTH + 1, world, wood=10, food=20, **quiet))
    p.step(scene(MONTH + 100, world, wood=28, food=20, **quiet))  # a load of 18
    p.step(scene(MONTH + 200, world, wood=12, food=20, **quiet))  # her poleturners took 16
    p.step(scene(2 * MONTH + 1, world, wood=12, food=20, **quiet))
    assert notes.of("month")[0]["made"]["wood"] == 18


def test_a_building_that_did_not_come_about_took_no_wood():
    p, said, notes, bridge, world, locked = seated()
    p.step(scene(3, world, wood=3, buildings=TOWN))
    hut = p.cost["BT_WOODCUTTERSHUT"]
    assert p.wood_built == hut
    p.order_ticks = 10
    p.step(scene(20, world, wood=0, buildings=TOWN))  # the hut has not shown: its place was no good
    assert "Holzfaellerhuette bei (102,97) ist nicht entstanden. Nächster Platz." in " ".join(said)
    assert p.wood_built == 0 and p.orders == []
    assert notes.of("outcome")[0]["result"] == "not_built"


def test_what_she_is_told_before_her_own_month_ends_comes_from_the_catalog_for_this_game(tmp_path):
    path = tmp_path / "worths.json"
    path.write_text(
        '{"measured": [{"game": "vanilla:1", "worth": {"fruit": 12.8, "wood": 14.0, "nothing": 3}},'
        ' {"game": "liga:2", "worth": {"fruit": 99}}]}',
        encoding="utf-8",
    )
    assert run.told(str(path), "vanilla:1") == {W.FRUIT: 12.8, W.WOOD: 14.0}
    assert run.told(str(path), "another:3") == {}
    assert run.told(str(tmp_path / "none.json"), "vanilla:1") == {}
    assert set(run.told(run.PRIOR, "vanilla:8383664")) <= set(
        W.CHAINS
    )  # the file she ships with reads


def test_another_file_of_the_game_with_the_same_code_is_told_the_same():
    steam = "vanilla:8376320"  # source: ai/catalog/worths.json, same_code_source
    assert run.told(run.PRIOR, steam) == run.told(run.PRIOR, "vanilla:8383664") != {}
    assert run.told(run.PRIOR, "vanilla:0") == {}


# --- after team probe 17 (25.12.2026): no race of hosts, piles, one trial a month, wood by reckoning ---


def swordsmen(count, first=200):
    """Swordsmen of hers who stand at her keep."""
    return [(first + i, 2, SWORDSMAN, HOME[0] + i % 8, HOME[1] + 2 + i // 8) for i in range(count)]


def waits_for(p, men, what="lord"):
    """Her council wants to have so many men at home for the next strike on place 1."""
    p.council.strikes.offer = lambda s: (1, men, what)


@pytest.mark.parametrize(
    "why, income, buys",
    [
        ("their gold is together within the month, that of the farm is not", 1.0, False),
        ("their gold takes her longer than the farm to bring its price back", 0.01, True),
    ],
)
def test_gold_of_men_she_waits_for_buys_wood_only_for_what_brings_it_back_until_they_are_here(
    why, income, buys
):
    p, said, notes, bridge, world, locked = seated(known={W.WOOD: 1.0, W.FRUIT: 12.8})
    stands = dict(MARKET, **{"2:3": 1, "2:19": 1, "2:32": 1})
    castle = {"buildings": stands, "workers": {"2:3": 1, "2:13": 1}, "food": 500, **LATER}
    waits_for(p, 4)
    p.council.strikes.first = lambda _s: True  # they bring more than her castle would
    # 50 gold beyond her reserve: not one of the four, but the wood of a farm
    guard, gold = archers(ARCHERS_HOME), run.army.GOLD_RESERVE + 50
    p.income = lambda: income
    p.step(scene(3, world, guard, gold=gold, peasants=1, popularity=100, **castle))
    assert bridge.recruits() == [], "she cannot pay one of them yet"
    assert (W.WOOD in bridge.buys()) is buys, why


def test_what_she_cannot_go_on_without_she_buys_with_the_gold_of_men_who_are_not_here_yet():
    # her start gold: 16 men cost 960 of it, and none of them comes before she has houses, huts and farms
    p, said, notes, bridge, world, locked = seated()
    waits_for(p, 16)
    p.step(scene(3, world, gold=1260, peasants=5, popularity=100, buildings={"2:19": 1, "2:26": 1}))
    bought = len(bridge.buys()) * run.economy.LOT * p.buying[W.WOOD]
    assert bought > 1260 - run.army.GOLD_RESERVE - 16 * run.army.PRICE[run.army.ASSASSIN]


def test_a_pile_feeds_another_workshop_only_after_a_month_in_which_it_grew_with_no_new_one(
    monkeypatch,
):
    monkeypatch.setattr(run.works, "BOUGHT", ())  # as if she baked
    # 18 bakeries stood at the flour of one wheat farm (team probe 17) - built one after the other while the pile
    # was above its level of the month's start, before any of them had taken a sack
    bread_best = {**KNOWN, W.BREAD: 90.0}
    stands = dict(MARKET, **{"2:3": 1, "2:19": 1, "2:30": 1, "2:34": 1, "2:17": 1})
    staffed = {"2:3": 1, "2:11": 1, "2:15": 3, "2:16": 1}
    castle = {"buildings": stands, "workers": staffed, "food": 500, **LATER}
    first = dict(castle, wares={W.FLOUR: 5})
    p, said, notes, bridge, world, locked = seated(known=bread_best, first=first)
    p.step(scene(MONTH + 1, world, wares={W.FLOUR: 5}, peasants=0, **castle))
    # flour has come in and a peasant is free. The pile is above the month's start - but nobody knows yet whether
    # her bakery will take it: the chain's source, not a second bakery
    p.step(scene(MONTH + 100, world, wares={W.FLOUR: 9}, peasants=1, wood=50, **castle))
    assert kinds_built(bridge) == ["BT_WHEATFARM"]
    shown(world, bridge)
    # the month ends with more flour than it began with, and no bakery was added in it: now one more
    more = dict(castle, buildings=dict(stands, **{"2:30": 2}))
    more["workers"] = dict(staffed, **{"2:11": 2})
    more["food"] = 600  # her people did not live on what lay in her store: she is not hungry
    p.step(scene(2 * MONTH + 1, world, wares={W.FLOUR: 9}, peasants=1, wood=50, **more))
    assert kinds_built(bridge) == ["BT_WHEATFARM", "BT_BAKERY"]
    assert p.fed == {W.FLOUR} and W.FLOUR not in p.piled
    shown(world, bridge)
    # that bakery is a new taker: the next free peasant is no baker, though the flour still lies there
    again = dict(more, buildings=dict(more["buildings"], **{"2:17": 2}))
    again["workers"] = dict(more["workers"], **{"2:16": 2})
    p.step(scene(2 * MONTH + 50, world, wares={W.FLOUR: 9}, peasants=1, wood=50, **again))
    assert kinds_built(bridge)[2:] == ["BT_WHEATFARM"]
    # and a month in which a bakery was added proves nothing, whatever the pile did
    p.step(scene(3 * MONTH + 1, world, wares={W.FLOUR: 30}, peasants=0, **again))
    assert W.FLOUR not in p.piled and p.fed == set()


def test_one_new_chain_is_begun_in_a_game_month():
    # every chain under trial at once left her peasants waiting for numbers (team probe 16); one trial at a time
    # held stone and iron back for 7000 ticks (team probe 17)
    world = with_deposits(World())
    p, said, notes, bridge, world, locked = seated(world=world, known={W.WOOD: 1.0})
    laid_out(p)
    # a hut, her granary, an armoury, market and post
    stands = dict(MARKET, **{"2:3": 1, "2:19": 1, "2:11": 1})
    # her people are content (peasants come fast, so her host is not due for a long time) and a workshop's gold is there
    plenty = {"wood": 100, "peasants": 1, "food": 500, "workers": {"2:3": 1}, "popularity": 100}
    plenty["gold"] = SHOP_GOLD
    plenty.update(LATER)
    guard = archers(ARCHERS_HOME)
    p.step(scene(3, world, guard, buildings=stands, **plenty))
    assert kinds_built(bridge) == ["BT_APPLEFARM"]  # the cheapest chain she has no number for
    assert notes.of("decision")[-1]["because"]["why"] == "trial"
    # the same month: the next free peasant goes to what she knows - with stone and iron in the ground to those, they wait for no month
    p.deposits = {"stone": [], "iron": []}
    shown(world, bridge)
    farmed = dict(stands, **{"2:32": 1})
    working = dict(plenty, workers={"2:3": 1, "2:13": 1})
    p.step(scene(4, world, guard, buildings=farmed, **working))
    assert kinds_built(bridge)[1:] == ["BT_POLETURNER"]
    assert notes.of("decision")[-1]["because"]["why"] == "worth"
    # the next month: the next chain
    p.deposits = {"stone": [HOME], "iron": [HOME]}
    shown(world, bridge)
    turned = dict(farmed, **{"2:14": 1})
    working = dict(plenty, workers={"2:3": 1, "2:13": 1, "2:18": 1})
    p.step(scene(MONTH + 3, world, guard, buildings=turned, **working))
    third = kinds_built(bridge)[2:]
    assert len(third) == 1 and third[0] not in (
        "BT_APPLEFARM",
        "BT_POLETURNER",
        "BT_WOODCUTTERSHUT",
    )
    assert notes.of("decision")[-1]["because"]["why"] == "trial"


def test_what_her_open_workplaces_would_bring_a_tick_goes_by_what_a_worker_of_each_brings():
    works, months = run.works, run.economy.MONTH_TICKS
    player = run.Player.__new__(run.Player)
    player.value = {works.WOOD: 1.0, works.BREAD: 9.0}.get  # nobody told her the others
    player.dear = lambda _picture, worths: {works.WOOD: 4 * worths[works.WOOD]}
    waiting = {works.HUT: 2, works.MILL: 1, works.INN: 3}
    # wood at the price she buys it at; an inn brings no ware
    assert player.would_bring({}, waiting) == pytest.approx((2 * 4.0 + 9.0) / months)
    assert player.would_bring({}, {}) == 0


def test_with_a_market_she_buys_the_wood_when_a_woodcutter_would_bring_less_than_it_costs():
    # 59 huts on one place, and by her own record 1 to 2.5 pieces a woodcutter a month (team probe 17)
    stands = dict(
        MARKET, **{"2:3": 1, "2:19": 1, "2:11": 1}
    )  # with a hut, her granary and an armoury
    short = {"wood": 4, "peasants": 1, "food": 500, "buildings": stands, "workers": {"2:3": 1}}
    short.update(LATER)
    short["popularity"] = (
        100  # peasants come fast: her host is not due for a long time, and its gold not set aside
    )
    spears_best = {**KNOWN, W.FRUIT: 5.0}
    # a woodcutter brings one piece a month: four gold at her market, and a farmer and a poleturner bring more
    p, said, notes, bridge, world, locked = seated(known={**spears_best, W.WOOD: 1.0})
    laid_out(p)
    guard = archers(ARCHERS_HOME)
    p.step(scene(3, world, guard, **short))
    assert (
        bridge.builds() == [] and bridge.buys() == []
    )  # no gold: she waits for the wood of the hut she has
    p.step(scene(4, world, guard, gold=SHOP_GOLD, **short))
    assert bridge.builds() == [] and bridge.buys() == [W.WOOD] * 2  # six pieces short: two lots
    assert "Für Lanzenmacher fehlen ihr" in said[-1]
    # five pieces a month are worth twenty gold there - more than a poleturner brings: a hut, gold or no gold
    p, said, notes, bridge, world, locked = seated(known={**spears_best, W.WOOD: 5.0})
    laid_out(p)
    p.step(scene(3, world, guard, gold=SHOP_GOLD, **short))
    assert kinds_built(bridge) == ["BT_WOODCUTTERSHUT"] and bridge.buys() == []
    assert notes.of("decision")[-1]["because"]["why"] == "wood"


def test_slaves_of_the_enemy_at_her_farms_are_attacked_by_as_many_of_her_men_and_she_says_so():
    # both of her places lost apple farms to the other's torches all through team probe 18, and nobody went for them
    p, said, notes, bridge, world, locked = seated()
    farm = (HOME[0] + run.army.HOME_RADIUS + 15, HOME[1])  # out of sight of her keep
    world.buildings = [(45, 2, TABLE["BT_APPLEFARM"]["laufzeit"], farm[0], farm[1], 0, 0)]
    host = monks(3)
    p.step(scene(3, world, host))
    slaves = [(700 + i, 1, 71, farm[0] + 3 + i, farm[1]) for i in range(2)]
    p.step(scene(4, world, host + slaves))
    assert bridge.attacks() == [([31, 32], 700)]  # the two of her three men who stand nearest
    assert (
        said[-1]
        == "Takt 4: 2 Gegner von Platz 1 sind an ihren Gebäuden, abseits vom Bergfried. 2 von 3 ihrer Leute greifen sie an - "
        "so viele, wie nach ihrer Rechnung gewinnen, und für jeden einen, soweit sie reichen."
    )
    told = orders(notes, "attack")[0]
    assert (told["mode"], told["because"]["reason"], told["because"]["place"]) == (
        "defend",
        "raid_at_home",
        1,
    )


def test_what_the_map_had_no_place_for_she_asks_for_again_the_next_month_and_says_it_once():
    # fire and the axe make room: in team probe 19 (25.12.2026) apple farms, wheat farms and iron mines were left out
    # for the rest of the match after one "no place", and place 3 built nothing for its nine free peasants
    p, said, notes, bridge, world, locked = seated(bridge=Bridge(free={72: 0}))
    stands = settled({"2:32": 0}, {"2:13": 0})
    p.step(scene(3, world, wood=5, **stands))
    assert "BT_APPLEFARM" in p.no_place and p.full == {"BT_APPLEFARM"}
    p.step(scene(MONTH + 1, world, wood=0, **stands))
    assert "BT_APPLEFARM" not in p.no_place and p.full == set()
    p.step(scene(MONTH + 2, world, wood=5, **stands))
    assert "BT_APPLEFARM" in p.no_place  # asked again, and still none
    assert len([line for line in said if "keinen freien Platz für" in line]) == 1
    assert "Sie fragt jeden Monat wieder danach." in " ".join(said)


# --- her castle: the wall around her granary (Daniel 18.10.2026; tried in vanilla 25.12.2026, team probes 19, 20) ---

STORE = (HOME[0] + 20, HOME[1])  # where her granary stands in these tests
KEEPERS = archers(
    8
)  # her guard: with fighters to lead she reads the list of buildings at every view


def walled(stone=8, wood=0, **more):
    """A castle of hers with a granary at STORE, the stone and the wood named, and nothing else to do."""
    world = World()
    world.buildings = [(9, 2, GRANARY["laufzeit"], STORE[0], STORE[1], 0, 0)]
    p, said, notes, bridge, world, locked = seated(world=world, **more)
    castle = {"buildings": dict(MARKET, **{"2:3": 1, "2:19": 1}), "workers": {"2:3": 1}, **LATER}
    castle.update(peasants=0, food=500)
    castle["wares"] = {W.STONE: stone}
    return p, said, notes, bridge, world, dict(castle, wood=wood)


def drags(bridge):
    return [
        c["spielbefehl"]["werte"] for c in bridge.sent if c.get("spielbefehl", {}).get("nr") == 25
    ]


def test_she_walls_her_granary_in_side_by_side_and_leaves_the_corners_open():
    p, said, notes, bridge, world, castle = walled()
    x, y = STORE
    for tick in (3, 4, 5, 6, 7):
        p.step(scene(tick, world, KEEPERS, **castle))
    assert drags(bridge) == [
        [x, y - 1, x + 3, y - 1, 25, 4],
        [x, y + 4, x + 3, y + 4, 25, 4],
        [x - 1, y, x - 1, y + 3, 25, 4],
        [x + 4, y, x + 4, y + 3, 25, 4],
    ]
    corners = {(x - 1, y - 1), (x + 4, y - 1), (x - 1, y + 4), (x + 4, y + 4)}
    assert not corners & world.walls and len(world.walls) == 16
    told = orders(notes, "wall")
    assert [(o["purpose"], o["number"], o["answer"]) for o in told] == [("castle", 4, "queued")] * 4
    assert "Zweck: Schutz für ihre Nahrung - die Ecken bleiben offen" in " ".join(said)
    assert p.ring_done  # this game's table has no killing pit: the wall is all there is
    sent = len(bridge.sent)
    p.step(scene(8, world, KEEPERS, **castle))
    more = [c for c in bridge.sent[sent:] if "wegkarte" in c or "spielbefehl" in c]
    assert more == []  # finished: the ring is neither asked for nor built at again


def test_the_stone_for_the_wall_is_not_sold_and_without_it_no_drag_is_sent():
    # 50 pieces of stone went at her market at tick 607 of team probe 17 - the stone her wall takes
    p, said, notes, bridge, world, castle = walled(stone=1)
    p.step(scene(3, world, KEEPERS, **castle))
    assert drags(bridge) == [] and [c for c in bridge.sent if "wegkarte" in c] == []
    assert p.keep[W.STONE] == 8  # two for each side of four tiles
    p, said, notes, bridge, world, castle = walled(stone=3)
    p.step(scene(3, world, KEEPERS, **castle))
    p.step(scene(4, world, KEEPERS, **dict(castle, wares={W.STONE: 1})))
    assert len(drags(bridge)) == 1 and p.keep[W.STONE] == 6  # one side stands, three are open


def test_a_drag_that_came_to_nothing_is_sent_again_the_next_month_and_another_side_goes_on():
    # the game drops the whole drag when somebody stands on one of its tiles (read from its code on the PC)
    p, said, notes, bridge, world, castle = walled()
    p.order_ticks = 10
    bridge.drags_fail = 1
    p.step(scene(3, world, KEEPERS, **castle))
    p.step(scene(4, world, KEEPERS, **castle))  # within the time a build takes to show: she waits
    assert len(drags(bridge)) == 1
    p.step(scene(20, world, KEEPERS, **castle))
    assert "ist nicht entstanden. Sie versucht es im nächsten Monat wieder." in " ".join(said)
    assert [d[:4] for d in drags(bridge)][1][1] == STORE[1] + 4  # the next side meanwhile
    for tick in (40, 60, 80):
        p.step(scene(tick, world, KEEPERS, **castle))
    assert (
        len(drags(bridge)) == 4 and not p.ring_done
    )  # three sides stand, the first waits for its month
    p.step(scene(MONTH + 1, world, KEEPERS, **castle))
    assert drags(bridge)[-1][:4] == [STORE[0], STORE[1] - 1, STORE[0] + 3, STORE[1] - 1]


def test_with_the_wall_whole_a_killing_pit_comes_to_each_corner_when_she_has_wood_and_nothing_else_to_build():
    table = dict(TABLE, BT_KILLINGPIT={"mapper": 98, "b": 1, "laufzeit": 67, "name": "Fallgrube"})
    world = World()
    world.buildings = [(9, 2, GRANARY["laufzeit"], STORE[0], STORE[1], 0, 0)]
    bridge = Bridge()
    bridge.world = world
    said, notes = [], Notes()
    p = run.Player(bridge, table, world, said.append, journal=notes, known=KNOWN)
    first = {"wood": 0}
    p.step(view(1, entry=GONE, **first))
    for _taken_then_stock in (1, 2):
        p.step(view(2, **first))
    castle = {"buildings": dict(MARKET, **{"2:3": 1, "2:19": 1}), "workers": {"2:3": 1}, **LATER}
    castle.update(peasants=0, food=500)
    castle["wares"] = {W.STONE: 8}
    for tick in (3, 4, 5, 6):
        p.step(scene(tick, world, KEEPERS, **castle))
    assert len(world.walls) == 16
    p.step(scene(7, world, KEEPERS, **castle))
    assert [b for b in bridge.builds() if b["mapper"] == 98] == []  # no wood for a pit
    x, y = STORE
    for i, tick in enumerate((8, 9, 10, 11)):
        p.step(scene(tick, world, KEEPERS, wood=6, **castle))
        pits = [(b["x"], b["y"]) for b in bridge.builds() if b["mapper"] == 98]
        world.buildings.append((50 + i, 2, 67, pits[-1][0], pits[-1][1], 0, 0))
    assert pits == [(x - 1, y - 1), (x + 4, y - 1), (x - 1, y + 4), (x + 4, y + 4)]
    decision = [d for d in notes.of("decision") if d["wanted"] == "BT_KILLINGPIT"][0]
    assert (decision["purpose"], decision["answer"]) == ("castle", "queued")
    p.step(scene(12, world, KEEPERS, wood=6, **castle))
    assert p.ring_done and "eingemauert, an 4 Ecken liegen Fallgruben" in said[-1]


def test_her_picture_names_who_stands_where_by_kind_for_the_reckoning_of_a_fight():
    p, said, notes, bridge, world, locked = seated()
    his_home = [(500 + i, 1, SWORDSMAN, OTHER[0] + i, OTHER[1]) for i in range(3)]
    his_field = [(600, 1, ARCHER, HOME[0] + 60, HOME[1])]
    mine = archers(2) + monks(1)
    view_now = scene(3, world, mine + his_home + his_field)
    units = run.situation.units_seen(
        run.record.tables.table(world("lagebild.txt"), run.record.tables.UNIT_COLUMNS)[1], 2
    )
    picture = run.situation.read(view_now, units, {2: HOME, 1: OTHER}, 2)
    assert picture["defence_kinds"] == {1: {SWORDSMAN: 3}} and picture["field_kinds"] == {
        1: {ARCHER: 1}
    }
    # her shooters fight beside her men at home - her lord is not counted: a fight he alone outlives is not won
    # (the third checker's P5, 25.12.2026)
    assert picture["home_kinds"] == {ARCHER: 2}
    assert sorted(picture["kinds"].values()) == sorted([ARCHER, ARCHER, MONK])
    blind = run.situation.read(view_now, None, {2: HOME, 1: OTHER}, 2)
    assert blind["defence_kinds"] == {}


# --- inns and a chapel: popularity that carries the tax (Daniel 24.12.2026, 23:42: "bierwirtschaft und religion") ---

COMFORT_TABLE = dict(
    TABLE,
    BT_INN={"mapper": 92, "b": 5, "laufzeit": 22, "name": "Schenke"},
    BT_CHAPEL={"mapper": 95, "b": 6, "laufzeit": 36, "name": "Kapelle"},
)  # source: VillageStudio/lib/gebaeude.json and shc-lexicon mapper_types.json
MODEST = {
    **KNOWN,
    13: 5.0,
    2: 1.0,
    14: 0.6,
}  # no chain of hers brings more than five gold a worker a month - and her ale chain 0.6, its barrels at the
# price the market pays: what her file of experience says since team probe 31 (25.12.2026)


POOR = dict.fromkeys(KNOWN, 1.0)
POOR[14] = 0.3
# no chain of hers brings more than one gold a worker a month: there an inn pays also with its price counted (180
# gold spread over run.DURABLE_MONTHS) - for 60 people one inn carries a tax level more, 12 gold a month. And her ale
# chain 0.3: its barrels at the price the market takes are worth 0.6, less than her other chains - she buys her ale


def comfortable(monkeypatch, known=MODEST, **more):
    """A castle whose game knows inns and chapels, at their costs as vanilla named them on 25.12.2026 (team probe
    19): an inn 20 wood and 100 gold, a chapel 250 gold."""
    monkeypatch.setitem(COSTS, 22, 20)
    monkeypatch.setitem(GOLD_COSTS, 22, 100)
    monkeypatch.setitem(COSTS, 36, 0)
    monkeypatch.setitem(GOLD_COSTS, 36, 250)
    return seated(table=COMFORT_TABLE, known=known, **more)


CONTENT = {"population": 60, "housing": 80, "popularity": 100, "spare": 2, "food": 500, "wood": 50}
CONTENT.update(buildings=dict(MARKET, **{"2:3": 1, "2:19": 1}), workers={"2:3": 1}, peasants=1)


def test_with_ale_in_her_store_she_builds_an_inn_when_the_tax_it_carries_pays_for_its_innkeeper(
    monkeypatch,
):
    # 60 people who gain two points a week carry tax level 7; with one inn (half of them covered, one point more) level
    # 8, with two level 9: 12 gold a month more for each. An innkeeper costs her one gold (a worker of her best
    # chain), 2.8 for the ale he pours (a barrel at 20 gold in 7.2 months) and 7.5 for the inn itself (180 gold over
    # 24 months) - both inns pay
    p, said, notes, bridge, world, locked = comfortable(monkeypatch, known=POOR)
    rich = run.army.GOLD_RESERVE + 500
    guard = archers(ARCHERS_HOME)
    p.step(scene(3, world, guard, gold=rich, wares={W.ALE: 2}, **CONTENT))
    assert [b["mapper"] for b in bridge.builds()] == [92]
    decision = notes.of("decision")[-1]
    assert (decision["wanted"], decision["purpose"]) == ("BT_INN", "popularity")
    assert "baut Schenke" in " ".join(said) and "Zweck: Beliebtheit" in " ".join(said)
    assert (
        p.keep[W.ALE] == 3
    )  # the ale her two inns take stays in her store, and a barrel beside it
    assert bridge.buys() == []  # ale lies there: nothing to buy
    # no ale in her store: no inn (Daniel 10.11.2026: "Schenke, wenn Bier im Lager ist") - she buys a lot of it
    p, said, notes, bridge, world, locked = comfortable(monkeypatch, known=POOR)
    p.step(scene(3, world, guard, gold=rich, **CONTENT))
    assert 92 not in [b["mapper"] for b in bridge.builds()]
    assert bridge.buys() == [W.ALE]
    assert (
        "Takt 3: kauft Bier am Markt (20 Gold das Fass, 5 Fässer): Nach ihrer Rechnung lohnen sich 2 Schenken, und "
        "eine Schenke kommt erst, wenn Bier im Lager liegt. Zweck: %s."
        % run.PURPOSE_TEXT["popularity"]
        in said
    )
    bought = orders(notes, "buy")[-1]
    assert (bought["ware"], bought["number"], bought["purpose"]) == (W.ALE, 5, "popularity")
    assert bought["because"] == {"stock": 0, "gold": rich}
    # not the gold for it beside her reserve: no inn
    p, said, notes, bridge, world, locked = comfortable(monkeypatch, known=POOR)
    short = run.army.GOLD_RESERVE + p.price["BT_INN"]["gold"] - 1
    p.step(scene(3, world, guard, gold=short, wares={W.ALE: 2}, **CONTENT))
    assert 92 not in [b["mapper"] for b in bridge.builds()]
    # a chain of hers brings more than the inn's tax: the peasant goes there
    monkeypatch.setitem(COSTS, 22, 20)
    p, said, notes, bridge, world, locked = seated(table=COMFORT_TABLE, known={**MODEST, 13: 12.5})
    p.step(scene(3, world, guard, gold=rich, wares={W.ALE: 2}, **CONTENT))
    assert 92 not in [b["mapper"] for b in bridge.builds()]


def test_she_builds_no_chapel_one_gave_her_popularity_nothing(monkeypatch):
    # team probe 22 (25.12.2026): a chapel on each of her places from tick 2600 and 3300 on, 250 gold each - and at tick
    # 19557 the eye's pop_religion read 0 with 112 and 113 people
    p, said, notes, bridge, world, locked = comfortable(monkeypatch)
    p.no_place = set(
        TABLE
    )  # the map has no place left for any workplace of hers: a peasant is free, and gold lies there
    guard = archers(ARCHERS_HOME)
    p.step(scene(4, world, guard, gold=run.army.GOLD_RESERVE + 2000, **CONTENT))
    assert bridge.builds() == []


def test_wood_is_bought_for_the_armoury_of_a_chain_she_knows_to_pay():
    # team probe 21 (25.12.2026, place 2 at tick 5764): "Das ging nicht (KeyError: 'BT_ARMORY')" - her reckoning had
    # named the armoury before the first poleturner, and the question whether its workers bring the wood's gold back
    # looked for workers an armoury does not have
    stands = dict(MARKET, **{"2:3": 1, "2:19": 1})
    short = {"wood": 2, "peasants": 1, "food": 500, "buildings": stands, "workers": {"2:3": 1}}
    short.update(LATER)
    short["popularity"] = 100
    spears_best = {**KNOWN, W.FRUIT: 1.0, W.WOOD: 1.0}
    p, said, notes, bridge, world, locked = seated(known=spears_best)
    laid_out(p)
    guard = archers(ARCHERS_HOME)
    p.step(scene(3, world, guard, gold=SHOP_GOLD, **short))
    # the armoury (5 wood) and the poleturner behind it (10): thirteen pieces short, three lots
    assert bridge.buys() == [W.WOOD] * 3
    assert (
        "Für ihre nächsten 2 Gebäude (Waffenkammer, Lanzenmacher) fehlen ihr 13 Holz"
        in " ".join(said)
    )
    assert not [line for line in said if "Das ging nicht" in line]


def test_without_a_market_a_woodcutters_wood_is_worth_what_the_market_pays_and_no_hut_comes_for_want_of_wood():
    # what he "saves her at the market" needs a market: without one there is nothing she could buy wood at
    stands = {
        "2:3": 1,
        "2:19": 1,
        "2:11": 1,
        "2:8": 1,
    }  # a hut, granary, armoury and post - no market
    short = {"wood": 4, "peasants": 1, "food": 500, "buildings": stands, "workers": {"2:3": 1}}
    short.update(LATER)
    short["popularity"] = 100
    spears_best = {**KNOWN, W.FRUIT: 1.0, W.WOOD: 5.0}
    p, said, notes, bridge, world, locked = seated(known=spears_best)
    laid_out(p)
    p.no_place.add("BT_MARKETPLACE")  # the map has no place for one
    guard = archers(ARCHERS_HOME)
    p.step(scene(3, world, guard, gold=SHOP_GOLD, **short))
    assert bridge.builds() == [] and bridge.buys() == []


def test_the_worth_of_a_chain_is_the_mean_of_her_last_months():
    # a forest thins, and the farms near her granary are taken first: a chain's first months say little of its next
    # workplace
    p, said, notes, bridge, world, locked = seated(known={W.WOOD: 9.0})
    assert (
        p.value(W.WOOD) == 9.0 and p.value(W.IRON) is None
    )  # before her first month: what she was told
    p.sums[W.WOOD] = [9.0, 9.0, 9.0, 1.0, 2.0, 3.0]
    assert p.value(W.WOOD) == 2.0
    p.sums[W.WOOD] = [4.0]
    assert p.value(W.WOOD) == 4.0


# --- the third checker's findings in her starter (25.12.2026) ---


def test_a_view_without_the_lists_frees_none_of_the_gold_that_lies_ready_for_her_fighters():
    # the third checker's P17: at such a view the chest read as empty, and she bought wood with its gold
    p, said, notes, bridge, world, locked = seated()
    his = [(400 + i, 1, SWORDSMAN, OTHER[0] + i, OTHER[1]) for i in range(12)]
    units = archers(ARCHERS_HOME) + his
    view_now = scene(3, world, units, gold=5000)
    listed = run.situation.units_seen(
        run.record.tables.table(world("lagebild.txt"), run.record.tables.UNIT_COLUMNS)[1], 2
    )
    seen = run.situation.read(view_now, listed, {2: HOME, 1: OTHER}, 2)
    blind = run.situation.read(view_now, None, {2: HOME, 1: OTHER}, 2)
    p.open_needs, p.coming = [], {}
    chest = run.army.watch_chest(seen)
    assert chest > 0
    free = 5000 - run.army.GOLD_RESERVE - chest
    assert p.gold_to_spare(seen) == p.gold_to_spare(blind) == free
    # an open need holds its gold back, too - that of a strike not from what is worth its gold until the men are here
    price = run.army.PRICE
    p.open_needs = [
        {"purpose": "raid", "unit_type": ARCHER, "missing": 3},
        {"purpose": "strike", "unit_type": run.army.ASSASSIN, "missing": 4},
    ]
    p.strike_first = True
    assert p.gold_to_spare(seen, men=False) == free - 3 * price[ARCHER]
    assert p.gold_to_spare(seen) == free - 3 * price[ARCHER] - 4 * price[run.army.ASSASSIN]
    # and when her castle makes more of it, a strike holds back none (strike.Strikes.first)
    p.strike_first = False
    assert p.gold_to_spare(seen) == free - 3 * price[ARCHER]


def test_a_chain_with_people_in_it_that_brings_nothing_for_her_last_months_is_worth_nothing():
    # P14: told 9.9 for iron, six staffed mines, 12 months without a piece - the number stood, and she built on.
    # Two months may be its first corn growing (the test above); RECENT such months are her last months
    # an iron mine with its miner and its fetcher, and beside it a wheat farm without mill and bakery
    worked = dict(WORKED, **{"2:5": 1, "2:30": 1})
    castle = {"buildings": worked, "workers": dict(AT_WORK, **{"2:31": 1, "2:32": 1, "2:11": 1})}
    told = {W.IRON: 9.9, W.BREAD: 9.9}
    p, said, notes, bridge, world, locked = seated(known=told, first=castle)
    quiet = dict(castle, peasants=0)
    for month in range(1, run.RECENT + 1):
        assert p.value(W.IRON) == 9.9
        p.step(scene(month * MONTH + 1, world, food=20, **quiet))
        p.step(scene(month * MONTH + 100, world, food=20, **quiet))
    p.step(scene((run.RECENT + 1) * MONTH + 1, world, food=20, **quiet))
    assert p.value(W.IRON) == 0.0 and notes.of("month")[-1]["worth"]["iron"] == 0.0
    # the fourth checker's Q4: a chain whose last workshop does not stand cannot bring its ware yet - a hop farm
    # without a brewery was rated at 0 after three months, and the brewery never came (team probe 30)
    assert p.value(W.BREAD) == 9.9 and "bread" not in notes.of("month")[-1]["worth"]


def test_the_wood_a_workshop_takes_from_her_stockpile_is_no_gain_of_its_chain():
    # P15: bows and spears were reckoned as if their wood were free. A round of spears takes 1 wood, one of bows 2 (read
    # from the game's code, shc-lexicon worker_states), and makes one and a half pieces - at what the market pays for
    # wood, or at what it costs her there in a month in which she bought wood
    assert run.works.WOOD_TAKEN == {W.SPEARS: 1, W.BOWS: 2, W.CROSSBOWS: 3}
    castle = {"buildings": {"2:3": 1, "2:19": 1, "2:14": 1}, "workers": {"2:3": 1, "2:18": 1}}
    p, said, notes, bridge, world, locked = seated(known={}, first=castle)
    quiet = dict(castle, peasants=0)
    p.step(scene(MONTH + 1, world, wood=10, **quiet))
    p.step(scene(MONTH + 100, world, wood=10, wares={W.SPEARS: 4}, **quiet))
    p.step(scene(2 * MONTH + 1, world, wood=10, wares={W.SPEARS: 4}, **quiet))
    sells, wood, costs = p.prices[W.SPEARS], p.prices[W.WOOD], p.buying[W.WOOD]
    rounds = 4 / 1.5
    assert p.value(W.SPEARS) == pytest.approx(4 * sells - rounds * wood)
    assert notes.of("month")[-1]["worth"]["spears"] == round(4 * sells - rounds * wood, 1)
    p.bought = {W.WOOD: 5}
    p.step(scene(2 * MONTH + 100, world, wood=10, wares={W.SPEARS: 8}, **quiet))
    p.step(scene(3 * MONTH + 1, world, wood=10, wares={W.SPEARS: 8}, **quiet))
    assert notes.of("month")[-1]["worth"]["spears"] == round(4 * sells - rounds * costs, 1)


def test_gold_that_changes_before_bought_wood_shows_lets_no_second_purchase_out():
    # P17: "nothing again before the eye shows the wood" - but her gold going from 700 to 701 with the wood still
    # not in her store let a second lot out
    p, said, notes, bridge, world, locked = seated()
    stands = dict(MARKET, **{"2:3": 1, "2:19": 1})
    idle = {"peasants": 1, "food": 50, "workers": {"2:3": 1}, "buildings": stands, **LATER}
    spare = run.army.GOLD_RESERVE + 60
    guard = archers(ARCHERS_HOME)
    p.step(scene(3, world, guard, wood=2, gold=spare, **idle))
    assert bridge.buys() == [W.WOOD]
    p.step(scene(4, world, guard, wood=2, gold=spare + 1, **idle))
    assert bridge.buys() == [W.WOOD]
    p.step(scene(5, world, guard, wood=7, gold=spare - 20, **idle))  # it has come
    assert kinds_built(bridge) == ["BT_APPLEFARM"]


def test_a_market_that_takes_no_purchase_is_not_asked_again_that_game_month_and_she_plans_with_her_own_wood():
    # P17: 57 tries at a market that refused for good, and no building in all that time
    p, said, notes, bridge, world, locked = seated(Bridge(not_taken={"spielbefehl": 1}))
    stands = dict(MARKET, **{"2:3": 1, "2:19": 1})
    idle = {"peasants": 1, "food": 50, "workers": {"2:3": 1}, "buildings": stands, **LATER}
    spare = run.army.GOLD_RESERVE + 60
    guard = archers(ARCHERS_HOME)
    p.step(scene(3, world, guard, wood=2, gold=spare, **idle))
    assert bridge.buys() == [W.WOOD] and p.shut == {W.WOOD: 0}
    assert "Sie baut diesen Monat mit dem Holz, das sie hat" in " ".join(said)
    for tick in (4, 5, 6):
        p.step(scene(tick, world, guard, wood=2, gold=spare, **idle))
    assert bridge.buys() == [W.WOOD]
    p.step(scene(MONTH + 3, world, guard, wood=2, gold=spare, **idle))
    assert bridge.buys() == [W.WOOD, W.WOOD]  # the next month she asks again


PITS = dict(TABLE, BT_KILLINGPIT={"mapper": 98, "b": 1, "laufzeit": 67, "name": "Fallgrube"})


def ringed(table=PITS):
    """Her granary at STORE with its wall whole, in a game whose table has killing pits; nothing else to do."""
    world = World()
    world.buildings = [(9, 2, GRANARY["laufzeit"], STORE[0], STORE[1], 0, 0)]
    bridge = Bridge()
    bridge.world = world
    said, notes = [], Notes()
    p = run.Player(bridge, table, world, said.append, journal=notes, known=KNOWN)
    p.step(view(1, entry=GONE, wood=0))
    for _taken_then_stock in (1, 2):
        p.step(view(2, wood=0))
    castle = {"buildings": dict(MARKET, **{"2:3": 1, "2:19": 1}), "workers": {"2:3": 1}, **LATER}
    castle.update(peasants=0, food=500)
    castle["wares"] = {W.STONE: 8}
    for tick in (3, 4, 5, 6, 7):
        p.step(scene(tick, world, KEEPERS, **castle))
    assert len(world.walls) == 16 and p.ring_whole
    return p, said, notes, bridge, world, castle


def pit_orders(bridge):
    return [(b["x"], b["y"]) for b in bridge.builds() if b["mapper"] == 98]


def test_with_the_wall_whole_she_keeps_no_stone_and_the_pits_come_all_the_same():
    # P12: with the wall whole she sold the rest of her stone - and with fewer than 2 pieces left the pits never
    # came, though a pit takes no stone
    p, said, notes, bridge, world, castle = ringed()
    assert W.STONE not in p.keep
    sold = dict(castle, wares={W.STONE: 0})
    p.step(scene(8, world, KEEPERS, wood=6, **sold))
    x, y = STORE
    assert pit_orders(bridge) == [(x - 1, y - 1)]


def test_a_pit_that_did_not_come_about_took_no_wood_and_without_a_time_limit_its_order_stays_open():
    # P16: four pits that did not come read as 24 wood her one woodcutter had brought. P18: without the time an
    # order may stay open (limits.py) a pit counted as failed at the very next view
    p, said, notes, bridge, world, castle = ringed()
    x, y = STORE
    p.step(scene(8, world, KEEPERS, wood=6, **castle))
    assert p.wood_built == run.castle.PIT_WOOD and p.order_ticks is None
    p.step(scene(9, world, KEEPERS, wood=0, **castle))
    assert p.pit_bad == set() and (x - 1, y - 1) in p.pit_asked
    p.order_ticks = 10
    p.step(scene(30, world, KEEPERS, wood=0, **castle))
    assert p.pit_bad == {(x - 1, y - 1)} and p.wood_built == 0


def test_a_pit_that_has_done_its_work_is_dug_again():
    p, said, notes, bridge, world, castle = ringed()
    for i, tick in enumerate((8, 9, 10, 11)):
        p.step(scene(tick, world, KEEPERS, wood=6, **castle))
        world.buildings.append((50 + i, 2, 67, *pit_orders(bridge)[-1], 0, 0))
    p.step(scene(12, world, KEEPERS, wood=6, **castle))
    assert p.ring_done and len(pit_orders(bridge)) == 4
    world.buildings = [
        b for b in world.buildings if b[0] != 50
    ]  # somebody fell into the first one: it is gone
    p.step(scene(13, world, KEEPERS, wood=6, **castle))
    assert pit_orders(bridge)[-1] == pit_orders(bridge)[0] and len(pit_orders(bridge)) == 5


def test_a_granary_that_stands_elsewhere_gets_its_own_ring_and_the_open_drag_of_the_old_one_is_dropped():
    # P9: a drag sent and not yet settled, her granary burnt and built anew elsewhere - and every view from then on
    # ended in an error before her tax, her trade and her fighters were looked at
    p, said, notes, bridge, world, castle = walled()
    bridge.drags_fail = 1
    p.step(scene(3, world, KEEPERS, **castle))
    assert p.ring_asked is not None and len(drags(bridge)) == 1
    there = (STORE[0] + 30, STORE[1])
    world.buildings = [(9, 2, GRANARY["laufzeit"], there[0], there[1], 0, 0)]
    for tick in (4, 5, 6, 7, 8):
        p.step(scene(tick, world, KEEPERS, **castle))
    new = [d[:2] for d in drags(bridge)[1:]]
    assert new[0] == [there[0], there[1] - 1] and len(new) == 4 and p.ring_done


def test_a_finished_ring_is_looked_at_once_a_game_month_and_a_side_that_is_gone_is_drawn_again():
    # P18: a ring once finished was never looked at again
    p, said, notes, bridge, world, castle = walled()
    for tick in (3, 4, 5, 6, 7):
        p.step(scene(tick, world, KEEPERS, **castle))
    assert p.ring_done and len(drags(bridge)) == 4
    x, y = STORE
    world.walls -= {(x + i, y - 1) for i in range(4)}  # its north side is gone
    p.step(scene(8, world, KEEPERS, **castle))
    assert len(drags(bridge)) == 4  # the same game month: she does not look
    p.step(scene(MONTH + 1, world, KEEPERS, **castle))
    assert drags(bridge)[4][:4] == [x, y - 1, x + 3, y - 1] and not p.ring_done
    assert "fehlt wieder ein Stück (1 von 4 Seiten offen)" in " ".join(said)


def test_without_the_time_an_order_may_stay_open_a_drag_that_shows_nothing_yet_is_waited_for():
    # P18: the head of run.py says "without that entry an order stays open" - a drag counted as failed at the next view
    p, said, notes, bridge, world, castle = walled()
    assert p.order_ticks is None
    bridge.drags_fail = 1
    for tick in (3, 4, 5):
        p.step(scene(tick, world, KEEPERS, **castle))
    assert len(drags(bridge)) == 1 and p.ring_asked is not None


def test_a_purchase_that_never_showed_in_her_store_is_forgotten_when_the_game_month_ends():
    p, said, notes, bridge, world, locked = seated()
    stands = dict(MARKET, **{"2:3": 1, "2:19": 1})
    idle = {"peasants": 1, "food": 50, "workers": {"2:3": 1}, "buildings": stands, **LATER}
    spare = run.army.GOLD_RESERVE + 60
    guard = archers(ARCHERS_HOME)
    for tick in (3, 4, 400):
        p.step(scene(tick, world, guard, wood=2, gold=spare, **idle))
    assert (
        bridge.buys() == [W.WOOD] and p.order_ticks is None
    )  # no time limit: she waits for the wood
    p.step(scene(MONTH + 3, world, guard, wood=2, gold=spare, **idle))
    assert bridge.buys() == [W.WOOD, W.WOOD]


def test_a_pit_waits_while_a_building_of_hers_was_ordered_at_this_view():
    # her pits take the wood she has no better use for at that moment
    p, said, notes, bridge, world, castle = ringed()
    view_now = scene(8, world, KEEPERS, wood=6, **castle)
    units = run.situation.units_seen(
        run.record.tables.table(world("lagebild.txt"), run.record.tables.UNIT_COLUMNS)[1], 2
    )
    picture = run.situation.read(view_now, units, {2: HOME, 1: OTHER}, 2)
    p.pits(8, picture, STORE, GRANARY["b"], True)
    assert pit_orders(bridge) == []
    p.pits(8, picture, STORE, GRANARY["b"], False)
    assert len(pit_orders(bridge)) == 1


# --- five rules the third checker found no test for (his P19, 25.12.2026) ---


def test_gold_for_wood_has_to_be_back_within_a_year_and_that_of_her_men_until_they_are_here():
    p, said, notes, bridge, world, locked = seated()
    year = run.economy.PAYBACK_MONTHS
    means = {"gold": 1000, "income": 0.5, "fire": 1, "arrivals": 200}
    assert p.months_left({"means": means}, beside=False) == year, "she waits for nobody"
    p.strike_first = True
    p.open_needs = [{"purpose": "strike", "unit_type": run.army.ASSASSIN, "missing": 5}]
    assert p.months_left({"means": means}) == year, "it is not theirs"
    assert p.months_left({"means": means}, beside=False) == 4 * 200 / MONTH
    never = dict(means, arrivals=None)
    assert p.months_left({"means": never}, beside=False) == year
    ready = dict(means, fire=5)
    assert p.months_left({"means": ready}, beside=False) == 0, "they can be recruited now"


FAR = {"blind": False, "keeps": {2: HOME, 1: OTHER}, "enemies": [1], "means": {"income": 0.0}}


def test_an_army_that_sets_out_now_is_on_its_way_for_a_while():
    p, *_rest = seated()
    walk = run.army.distance(HOME, OTHER) * run.FASTEST
    assert p.warning(FAR) == walk > MONTH
    # the nearest castle counts, a beaten enemy's no more
    near = {**FAR["keeps"], 3: (HOME[0] + 60, HOME[1])}
    assert p.warning(dict(FAR, keeps=near, enemies=[1, 3])) == 60 * run.FASTEST
    assert p.warning(dict(FAR, enemies=[])) == 0
    # one that has set out, slaves at her houses, a view without the lists: no time at all
    slave = {"units": [700], "tiles": {700: HOME}, "at_her_keep": False}
    at_house = {"bands": [slave], "estate": [HOME]}
    for now in ({"approaching": {1: 4}}, at_house, {"blind": True}):
        assert p.warning(dict(FAR, **now)) == 0


def test_what_lies_ready_for_her_defence_is_what_she_cannot_earn_while_they_walk(monkeypatch):
    p, *_rest = seated()
    p.open_needs, p.coming = [], {}
    monkeypatch.setattr(run.army, "watch_chest", lambda s: 900)
    seen, walk = dict(FAR, gold=1000), p.warning(FAR)
    assert p.gold_to_spare(seen) == 100
    earning = dict(seen, means={"income": 500 / walk})
    assert p.gold_to_spare(earning) == pytest.approx(600, abs=1)
    assert p.gold_to_spare(dict(earning, approaching={1: 4})) == 100
    # and what comes back before they are here may have all of it, but not the price of men an open need asks for now
    assert p.gold_to_spare(seen, chest=False) == 1000
    assert p.months_left(seen, chest=False) == walk / MONTH < p.months_left(seen)
    price = run.army.PRICE[run.army.ARAB_SWORDSMAN]
    p.open_needs = [{"purpose": "defence", "unit_type": run.army.ARAB_SWORDSMAN, "missing": 3}]
    assert p.gold_to_spare(seen, chest=False) == 1000 - 3 * price


def test_a_workplace_that_costs_gold_may_have_that_of_men_who_come_later_than_it_comes_back():
    p, *_rest = seated()
    turner, ware = "BT_POLETURNER", W.SPEARS
    p.buying, p.value = {**p.buying, W.WOOD: 4.0}, lambda _ware: 20.0
    price, whole = p.price[turner]["gold"], p.price_of(turner)
    means = {"gold": 0, "income": 0.1, "fire": 9, "arrivals": 50}
    seen = dict(FAR, gold=price + 30, blind=True, means=means)
    p.chest_seen, p.strike_first = 0, True
    p.open_needs = []
    assert p.affords(turner, ware, seen) and p.affords(turner, ware, seen, 30)
    assert not p.affords(turner, ware, seen, 31)
    # ten men wait for 600 gold, and she earns 80 a month: it is back long before
    p.open_needs = [{"purpose": "strike", "unit_type": run.army.ASSASSIN, "missing": 10}]
    months = p.months_left(seen, beside=False)
    assert whole / 20.0 < months and p.affords(turner, ware, seen)
    # with less a man it is not, nor when they are here within the month
    p.value = lambda _ware: 0.9 * whole / months
    assert not p.affords(turner, ware, seen)
    p.value = lambda _ware: 20.0
    assert not p.affords(turner, ware, dict(seen, means=dict(means, income=9.0)))
    # what costs no gold she may always have
    assert p.affords(run.growth.HUT, W.WOOD, dict(seen, gold=0))


def after_a_raid(gold, wood=2):
    """(her, the picture and the numbers) of a castle raiders have been at: hardly any wood, and people at her fire."""
    p, *_rest = seated(known={**KNOWN, W.WOOD: 1.5, W.FRUIT: 7.0})
    stands = dict(MARKET, **{"2:3": 4, "2:19": 1, "2:32": 2, "2:1": 7})
    more = {"buildings": stands, "workers": {"2:3": 4, "2:13": 2}, "food": 40, "wood": wood}
    seen = scene(9, World(), gold=gold, peasants=22, population=50, housing=64, **more)
    picture = run.situation.read(seen, [], {2: HOME, 1: OTHER}, 2)
    picture["means"] = {"gold": gold, "income": 0.0, "fire": 22, "arrivals": 50}
    p.open_needs = [{"purpose": "strike", "unit_type": run.army.ASSASSIN, "missing": 12}]
    p.strike_first = True
    return p, picture, run.economy.counted(picture, seen, 2, p.types)


def test_while_her_fighters_hold_back_gold_her_castle_has_a_use_for_it_says_how_much():
    p, picture, s = after_a_raid(250)
    before = p.inns_due, p.well_at, p.elsewhere
    ticks = p.held_up(picture, s, 9)
    # a woodcutter at the price she buys wood at: its three pieces are back within two or three months
    assert ticks and MONTH < ticks < 4 * MONTH
    assert (p.inns_due, p.well_at, p.elsewhere) == before  # it was only a plan
    # nothing waits for gold when it is enough for both, when her own wood does, and when there is no gold
    for gold, wood in ((5000, 2), (250, 60), (0, 2)):
        p, picture, s = after_a_raid(gold, wood)
        assert p.held_up(picture, s, 9) is None, (gold, wood)


def test_she_knows_what_she_saves_for_while_she_cannot_pay_it_yet(monkeypatch):
    # match 20261230T154958Z: a mine cost 80 gold and an assassin 60, so with every 60 she raised one, and built nothing for 3,100 ticks
    p, picture, s = after_a_raid(0)
    monkeypatch.setattr(p, "wish", lambda *_told: ("BT_IRONMINE", W.IRON, None))
    monkeypatch.setattr(p, "earns", lambda *_told: 20.0)
    monkeypatch.setitem(p.price, "BT_IRONMINE", dict(p.price["BT_IRONMINE"], gold=80))
    p.saves_for(picture, s, 9)
    assert p.next_code == "BT_IRONMINE"
    assert p.next_pays == MONTH * p.price_of("BT_IRONMINE") / 20.0
    assert p.castle_wants(picture, s, 9) >= p.price["BT_IRONMINE"]["gold"] > 0
    # an inn that brings its price back sooner counts instead
    p.inns_due, p.inn_pays = 1, 7.0
    p.saves_for(picture, s, 9)
    assert p.next_pays == 7.0
    # what her own wood pays for is nothing to save for
    monkeypatch.setattr(p, "wish", lambda *_told: ("BT_APPLEFARM", W.FRUIT, None))
    p.inns_due = 0
    p.saves_for(dict(picture, wood=500), s, 9)
    assert p.next_code is None and p.next_pays is None


def test_she_saves_for_a_building_she_has_not_the_gold_for_either(monkeypatch):
    # she reckons what she would choose if she could pay for it: without that a mine for 80 gold was never a wish of hers
    p, picture, s = after_a_raid(0)
    monkeypatch.setattr(p, "earns", lambda *_told: 20.0)
    mine = "BT_IRONMINE"
    monkeypatch.setitem(p.price, mine, dict(p.price[mine], gold=80))

    def wish(seen, _s, _tick, _wood):
        pays = p.gold_to_spare(seen) >= p.price[mine]["gold"]
        return (mine if pays else None), W.IRON, None

    monkeypatch.setattr(p, "wish", wish)
    assert wish(picture, s, 9, 0)[0] is None  # as it is she cannot
    p.saves_for(picture, s, 9)
    assert p.next_code == mine
    # an inn there is no place for is nothing to save for
    p.inns_due, p.inn_pays = 1, 7.0
    monkeypatch.setattr(p, "no_place", {run.economy.INN: 9})
    p.saves_for(picture, s, 9)
    assert p.next_pays != 7.0


def test_her_look_weighs_the_next_peasant_and_her_fighters_hear_when_a_building_pays(monkeypatch):
    p, _said, _notes, _bridge, world, _locked = seated()
    world.buildings = his_houses(*HIS_CASTLE)
    told, heard = [], []
    monkeypatch.setattr(p, "weighed", lambda tick, weighs: told.append((tick, weighs)))
    means = p.means
    monkeypatch.setattr(p, "means", lambda *seen: heard.append(means(*seen)) or heard[-1])
    p.next_pays = 1234.0
    p.step(scene(3, world, monks(1) + assassins(), peasants=2))
    assert heard[0]["pays"] == 1234.0
    assert told[0][0] == 3 and "work" in told[0][1]


def test_she_says_what_the_next_peasant_is_for_whenever_that_changes():
    p, said, notes, *_rest = seated()
    p.weighed(3, {"work": 0.02, "lord": 0.01})  # work is the rule: nothing to say
    assert said == []
    for tick in (4, 5):
        p.weighed(tick, {"work": 0.02, "houses": 0.07})
    p.weighed(6, {"work": 0.02, "houses": 0.02})  # as much: he works
    assert said == [
        "Takt 4: Der nächste Bauer: Überfall (Gold je Takt: Arbeit 0.020, Überfall 0.070).",
        "Takt 6: Der nächste Bauer: Arbeit (Gold je Takt: Arbeit 0.020, Überfall 0.020).",
    ]
    assert [e.get("aim") for e in notes.of("event") if e["name"] == "peasant_for"] == [
        "houses",
        None,
    ]


def test_what_her_castle_has_a_use_for_goes_there_before_men_who_bring_less():
    p, picture, s = after_a_raid(250)
    before = p.inns_due, p.well_at, p.elsewhere
    wants = p.castle_wants(picture, s, 9)
    assert wants > 0 and (p.inns_due, p.well_at, p.elsewhere) == before  # it was only a plan
    strike, guard = {"purpose": "strike"}, {"purpose": "defence"}
    kept = run.army.GOLD_RESERVE
    for first, need, holds in ((False, strike, wants), (True, strike, 0), (False, guard, 0)):
        reckoned = {"castle_gold": wants, "strike_first": first}
        assert run.army.kept_from(reckoned, need) == kept + holds
    # the next inn that pays, and its first ale, are among it
    p.inns_due, inn = 1, {"gold": 100, "wood": 20}
    p.price = {**p.price, run.economy.INN: inn}
    assert p.castle_wants(picture, s, 9) >= wants + inn["gold"]


def test_a_building_brings_what_her_people_brought_before_the_raiders_came():
    p, picture, _s = after_a_raid(250)
    p.sums[W.FRUIT] = [0.0, 0.0]
    farm = run.growth.APPLE_FARM
    assert p.earns(farm, (farm, W.FRUIT, "worth"), picture) == 7.0
    p.sums[W.FRUIT] = [9.0]
    assert p.earns(farm, None, picture) == 9.0
    # a house the tax of those who come to live in it
    picture["tax_level"] = 6
    hovel = p.earns(run.growth.HOVEL, None, picture)
    assert hovel == pytest.approx(run.growth.HOVEL_HOLDS * 5 * run.economy.TAX_GOLD)
    assert p.earns("BT_GRANARY", None, picture) == 0


def test_wood_for_a_workplace_pays_back_with_all_who_work_there():
    # a quarry takes three people: all three bring what a worker of the chain brings
    p, said, notes, bridge, world, locked = seated()
    quarry = run.works.QUARRY
    crew = run.works.WORKS[quarry]["crew"]
    early = {"popularity": 100, "tick": 0, "wood": 0, "gold": 5000, "blind": True}
    months, a_worker, wood_costs = p.months_left(early), 3.0, 4.0
    p.sums[W.STONE], p.buying = [a_worker], {**p.buying, W.WOOD: wood_costs}
    pieces = int(
        a_worker * crew * months // wood_costs
    )  # the most wood their gold of that time buys
    assert crew > 1 and pieces > a_worker * months // wood_costs
    chosen = (quarry, W.STONE, "worth")
    p.cost = {**p.cost, quarry: pieces}
    assert p.pays_back(quarry, chosen, early) == months
    p.cost = {**p.cost, quarry: pieces + 1}
    assert p.pays_back(quarry, chosen, early) is None


def test_wood_that_came_from_the_market_alone_is_no_harvest_of_her_woodcutters():
    castle = {"buildings": dict(MARKET, **WORKED), "workers": AT_WORK}
    p, said, notes, bridge, world, locked = seated(known={}, first=castle)
    quiet = dict(castle, peasants=0)
    p.step(scene(MONTH + 1, world, wood=10, food=20, **quiet))
    p.bought = {W.WOOD: 10}  # two lots from the market
    p.step(scene(MONTH + 100, world, wood=20, food=20, **quiet))  # they have come
    p.step(scene(2 * MONTH + 1, world, wood=20, food=20, **quiet))
    assert p.value(W.WOOD) is None and all(
        "wood" not in month["made"] for month in notes.of("month")
    )


def test_wood_she_sold_in_the_month_was_brought_by_her_woodcutters_too():
    castle = {"buildings": dict(MARKET, **WORKED), "workers": AT_WORK}
    p, said, notes, bridge, world, locked = seated(known={}, first=castle)
    quiet = dict(castle, peasants=0)
    p.step(scene(MONTH + 1, world, wood=10, food=20, **quiet))
    p.step(scene(MONTH + 100, world, wood=10, food=20, **quiet))
    p.sales = {W.WOOD: 5}  # a lot went at her market
    p.step(scene(2 * MONTH + 1, world, wood=12, food=20, **quiet))
    assert notes.of("month")[0]["made"]["wood"] == 7  # two more in her store, and the five she sold


def test_a_workplace_built_for_its_worth_does_not_use_up_the_months_trial():
    p, said, notes, bridge, world, locked = seated(known={W.WOOD: 1.0})
    laid_out(p)
    # a hut, her granary, an armoury and a post - and no market, so that her gold buys no wood for the trial
    stands = dict(POST, **{"2:3": 1, "2:19": 1, "2:11": 1})
    p.no_place.add("BT_MARKETPLACE")
    plenty = {"peasants": 1, "food": 500, "workers": {"2:3": 1}, "popularity": 100}
    plenty["gold"] = SHOP_GOLD
    plenty.update(LATER)
    guard = archers(ARCHERS_HOME)
    # wood for a poleturner, not for a trial beside it: she builds what she knows
    p.step(scene(3, world, guard, buildings=stands, wood=12, **plenty))
    assert kinds_built(bridge) == ["BT_POLETURNER"]
    assert notes.of("decision")[-1]["because"]["why"] == "worth" and p.trial_month is None
    # the same month, with wood to spare: the trial of a new chain is still hers to begin
    shown(world, bridge)
    turned = dict(stands, **{"2:14": 1})
    working = dict(plenty, workers={"2:3": 1, "2:18": 1})
    p.step(scene(4, world, guard, buildings=turned, wood=100, **working))
    assert kinds_built(bridge)[1:] == ["BT_APPLEFARM"]
    assert notes.of("decision")[-1]["because"]["why"] == "trial"


# --- her lines on a machine without the game's German texts (Daniel's laptop, 25.12.2026) ---


class NamePage:
    """Stands in for ai/eye/eye_page.py."""

    def __init__(self, german):
        self.german = german

    def german_texts(self):
        return self.german

    def names(self):
        return {}, {1: "Hovel" if not self.german else "Hütte"}, {}


def test_without_the_games_german_texts_her_lines_take_the_names_of_the_building_table():
    # her lines said "Hovel", "Apple farm" and "Ox tether": the lexicon hands back English names when it cannot read
    # the game's German texts
    said = []
    assert run.building_names(said.append, NamePage(True)) == {1: "Hütte"} and said == []
    assert run.building_names(said.append, NamePage(False)) == {}
    assert "deutschen Texte des Spiels kann ich auf diesem Rechner nicht lesen" in said[0]
    # with no name from the lexicon a building is called as the building table calls it
    p, lines, notes, bridge, world, locked = seated()
    assert (
        p.names == {} and p.name("BT_APPLEFARM") == TABLE["BT_APPLEFARM"]["name"] == "Apfelplantage"
    )


def test_the_games_german_texts_count_as_missing_when_the_lexicons_helper_does_not_load(
    tmp_path, monkeypatch
):
    page = run.load("eye_page_for_this_test", "ai", "eye", "eye_page.py")
    monkeypatch.setattr(page, "LEXICON", str(tmp_path))  # a lexicon without its German helper
    monkeypatch.delitem(sys.modules, "wiki_de", raising=False)
    # a test that ran before may have loaded the real lexicon and left its folder on the path
    others = [p for p in sys.path if not os.path.exists(os.path.join(p, "wiki_de.py"))]
    monkeypatch.setattr(sys, "path", others)
    assert page.german_texts() is False


def test_the_purpose_of_a_recruit_for_her_defence_names_what_she_defends_against():
    assert run.PURPOSE_TEXT["defence"] % 3 == (
        "Abwehr gegen Platz 3 (sein Heer auf dem Weg zu ihr oder seine Brandstifter an ihren Gebäuden)"
    )


# --- her books of food: what her people ate was brought too (after team probe 27, 25.12.2026) ---


def well_fed(castle):
    """Her castle with 100 people at double rations: by the game's food clock a human's people eat 32 units of food
    a month then (100 people x 3 a tick x 2 x 800 ticks / 15000)."""
    assert run.economy.eaten_a_month(100, 4, percent=100) == 32
    return dict(castle, peasants=0, population=100, housing=100, rations=4)


def test_what_her_people_ate_in_the_month_was_brought_by_her_farms_too():
    # 154 people at double rations and 30 to 50 apples sold a month - and her month ends said an apple farmer brought
    # half an apple to one and a half: her people eat between two of her views what a farmer brings in that time
    castle = {"buildings": WORKED, "workers": AT_WORK}
    p, said, notes, bridge, world, locked = seated(known={}, first=castle)
    fed = well_fed(castle)
    for tick in (MONTH + 1, MONTH + 100, 2 * MONTH + 1):
        p.step(
            scene(tick, world, food=60, **fed)
        )  # her stock stands where it stood: all they ate was brought
    month = notes.of("month")[0]
    assert month["made"]["fruit"] == 32 and month["worth"]["fruit"] == 32 * p.prices[W.FRUIT]
    # the next month her stock shrinks by ten, and she sold five: 32 eaten, 10 less in store, 5 sold
    p.step(scene(2 * MONTH + 100, world, food=55, **fed))
    p.sold_food = 5
    p.step(scene(3 * MONTH + 1, world, food=50, **fed))
    assert notes.of("month")[1]["made"]["fruit"] == 32 - 10 + 5
    # a month in which her people grew from 100 to 150: they ate as 125 do
    more = dict(fed, population=150, housing=150)
    p.step(scene(3 * MONTH + 100, world, food=50, **more))
    p.step(scene(4 * MONTH + 1, world, food=50, **more))
    assert notes.of("month")[2]["made"]["fruit"] == 40  # 125 x 3 x 2 x 800 / 15000


def test_the_food_her_people_ate_is_shared_among_her_kinds_of_food_as_she_saw_them_come_in():
    # a wheat farm, a mill and a bakery, each with its worker: the whole chain of bread is at work
    worked = dict(WORKED, **{"2:30": 1, "2:34": 1, "2:17": 1})
    castle = {"buildings": worked, "workers": dict(AT_WORK, **{"2:11": 1, "2:15": 1, "2:16": 1})}
    p, said, notes, bridge, world, locked = seated(known={}, first=castle)
    fed = well_fed(castle)
    p.step(scene(MONTH + 1, world, food=60, wares={W.BREAD: 20}, **fed))
    p.step(
        scene(MONTH + 100, world, food=63, wares={W.BREAD: 21}, **fed)
    )  # three apples and a loaf came
    p.step(scene(2 * MONTH + 1, world, food=60, wares={W.BREAD: 20}, **fed))
    made = notes.of("month")[0]["made"]
    assert (made["fruit"], made["bread"]) == (24, 8)  # of 32 brought: three in four apples


def test_her_rations_reckon_with_what_the_people_of_a_place_she_holds_eat():
    # by the game's code a place she holds is no computer player: its people eat like a human's. Until 25.12.2026 she
    # reckoned her rations with 180 percent - a misreading of the game's 0xb4, which is 60 percent (the sixth
    # checker's T9)
    assert run.economy.eaten_a_month(100, 4) == 32 * run.economy.HELD_FOOD_PERCENT / 100


# --- the fourth checker's findings in her starter (25.12.2026) ---


def test_a_store_that_stood_empty_tells_nothing_of_what_her_people_ate():
    # Q7: with nothing in her store the food clock credited farmers who brought nothing with 21 to 32 gold a month
    castle = {"buildings": WORKED, "workers": AT_WORK}
    p, said, notes, bridge, world, locked = seated(known={}, first=castle)
    fed = well_fed(castle)
    for tick in (MONTH + 1, MONTH + 100, 2 * MONTH + 1):
        p.step(scene(tick, world, food=0, **fed))
    assert all("fruit" not in month["made"] for month in notes.of("month"))
    # one view of an empty store in a month is enough: then only what she saw come in counts
    p.step(scene(2 * MONTH + 100, world, food=3, **fed))  # three apples came
    p.step(scene(3 * MONTH + 1, world, food=3, **fed))
    assert notes.of("month")[-1]["made"]["fruit"] == 3


def test_food_whose_chain_is_not_whole_gets_no_share_of_what_her_people_ate():
    # Q7: a lone wheat farm was credited with 64 gold a worker
    worked = dict(WORKED, **{"2:30": 1})
    castle = {"buildings": worked, "workers": dict(AT_WORK, **{"2:11": 1})}
    p, said, notes, bridge, world, locked = seated(known={}, first=castle)
    fed = well_fed(castle)
    for tick in (MONTH + 1, MONTH + 100, 2 * MONTH + 1):
        p.step(scene(tick, world, food=60, **fed))
    made = notes.of("month")[0]["made"]
    assert made["fruit"] == 32 and "bread" not in made


def test_what_she_saw_come_into_her_store_counts_when_her_books_of_food_show_less():
    castle = {"buildings": WORKED, "workers": AT_WORK}
    p, said, notes, bridge, world, locked = seated(known={}, first=castle)
    fed = well_fed(castle)
    p.step(scene(MONTH + 1, world, food=60, **fed))
    p.step(scene(MONTH + 100, world, food=100, **fed))  # 40 apples came in before her eyes
    p.step(
        scene(2 * MONTH + 1, world, food=43, **fed)
    )  # 17 fewer than at the start: her books say 32 - 17
    assert notes.of("month")[0]["made"]["fruit"] == 40


def test_a_granary_that_stands_elsewhere_forgets_the_pit_tiles_of_the_old_one():
    p, said, notes, bridge, world, castle = ringed()
    p.pit_bad = {(STORE[0] - 1, STORE[1] - 1)}
    there = (STORE[0] + 30, STORE[1])
    world.buildings = [(9, 2, GRANARY["laufzeit"], there[0], there[1], 0, 0)]
    p.step(scene(8, world, KEEPERS, **castle))
    assert p.pit_bad == set() and p.ring_at == there


def test_no_building_of_hers_is_placed_on_the_tiles_her_granarys_wall_takes():
    # team probes 31 and 32 (25.12.2026): an apple farm right beside the new granary stood on the fourth side of its
    # wall - that side never came
    p, said, notes, bridge, world, castle = walled(stone=0)
    p.step(scene(3, world, KEEPERS, **castle))
    assert p.stores == [STORE]
    fits = p.allowed("BT_APPLEFARM")
    x, y = STORE
    assert not fits((x + 4, y)) and not fits(
        (x - 10, y - 10)
    )  # on its east side; on its north-west corner
    far = (x + 40, y + 40)
    assert fits(far) and p.allowed("BT_GRANARY")(far)
    # the fifth checker's S5: at a view without the list of buildings the granary she walled last keeps its ring -
    # one building there costs a side of the wall and the pits for the match
    assert p.ring_at == STORE
    p.stores, p.doors = [], None
    unlisted = p.allowed("BT_APPLEFARM")
    assert unlisted is not None and not unlisted((x + 4, y)) and unlisted(far)


# --- the fifth checker's findings in her starter (25.12.2026, morning) ---


def test_an_empty_month_of_a_chain_that_is_not_whole_says_nothing_also_after_the_chain_has_brought():
    # S3: the fix for Q4 held only for a chain that had never brought anything - after one good month every month
    # without a brewery went into her books, and into her file of experience, as 0 ("Bier 1 Gold" at the start of
    # team probes 32 and 33, and no workplace of bread or ale in either)
    whole = {
        "buildings": dict(WORKED, **{"2:31": 1, "2:18": 1}),  # a hop farm and a brewery
        "workers": dict(AT_WORK, **{"2:12": 1, "2:17": 1}),
    }
    p, said, notes, bridge, world, locked = seated(known={}, first=whole)
    brewing = dict(whole, peasants=0)
    p.step(scene(MONTH + 1, world, food=20, **brewing))
    p.step(scene(MONTH + 100, world, food=20, wares={W.ALE: 4}, **brewing))
    p.step(scene(2 * MONTH + 1, world, food=20, wares={W.ALE: 4}, **brewing))
    good = p.value(W.ALE)
    assert good and notes.of("month")[-1]["worth"]["ale"] == good
    months = len(notes.of("month"))
    # the brewery is gone, the hop farm goes on
    lone = {"buildings": dict(WORKED, **{"2:31": 1}), "workers": dict(AT_WORK, **{"2:12": 1})}
    lone = dict(lone, peasants=0)
    for month in range(2, 3 + run.RECENT):
        p.step(scene(month * MONTH + 100, world, food=20, wares={W.ALE: 4}, **lone))
        p.step(scene((month + 1) * MONTH + 1, world, food=20, wares={W.ALE: 4}, **lone))
    assert p.value(W.ALE) == good
    assert all("ale" not in month["worth"] for month in notes.of("month")[months:])


def test_a_store_that_is_empty_at_the_view_that_closes_the_month_tells_nothing_either():
    # S9: the closing view was not looked at - three pieces all month and none at the close read as "her people ate
    # their fill", 29 apples to her farmers
    castle = {"buildings": WORKED, "workers": AT_WORK}
    p, said, notes, bridge, world, locked = seated(known={}, first=castle)
    fed = well_fed(castle)
    p.step(scene(MONTH + 1, world, food=3, **fed))
    p.step(scene(MONTH + 100, world, food=3, **fed))
    p.step(scene(2 * MONTH + 1, world, food=0, **fed))
    assert all("fruit" not in month["made"] for month in notes.of("month"))


def test_her_line_counts_all_her_men_and_says_over_how_many_enemies_they_are_spread():
    # 25.12.2026: her men at home are dealt out over the enemies at her keep - the line named only the first order
    p, said, notes, bridge, world, locked = seated()
    host = monks(4)
    p.step(scene(3, world, host))
    raiders = [(700, 1, SPEARMAN, HOME[0] + 6, HOME[1]), (701, 1, SPEARMAN, HOME[0] + 9, HOME[1])]
    p.step(scene(4, world, host + raiders))
    assert sorted(len(units) for units, _target in bridge.attacks()) == [1, 1]
    assert {target for _units, target in bridge.attacks()} == {700, 701}
    line = "Takt 4: Feinde an ihrem Bergfried (2). 2 von 4 Nahkämpfern greifen sie an, verteilt auf 2 von ihnen."
    assert said[-1] == line


# --- wells: the fire watch that puts her burning buildings out (25.12.2026, after the long probes 34 to 41) ---

WELL_TABLE = dict(TABLE, BT_WELL={"mapper": 330, "b": 3, "laufzeit": 27, "name": "Brunnen"})
# source: VillageStudio/lib/gebaeude.json (M_MAPPER_WELL)
OPENED = {"buildings": dict(MARKET, **{"2:3": 1, "2:19": 1}), "workers": {"2:3": 1}, "food": 500}
OPENED.update(LATER)
ENOUGH = run.army.GOLD_RESERVE + 30


def watered(monkeypatch, buildings=(), **more):
    """A castle whose game knows the well - no wood and 30 gold, as vanilla named it on 25.12.2026 (team probe 19) -,
    with the buildings named in the eye's list, her guard to lead (so she reads that list) and her opening done."""
    monkeypatch.setitem(COSTS, 27, 0)
    monkeypatch.setitem(GOLD_COSTS, 27, 30)
    world = World()
    world.buildings = list(buildings)
    return seated(world=world, table=WELL_TABLE, **more)


def wells_built(bridge):
    return [b for b in bridge.builds() if b["mapper"] == 330]


def test_after_her_opening_she_builds_a_well_at_her_keep_and_says_what_for(monkeypatch):
    # the long probes of 25.12.2026: buildings burned at 13 to 44 of 100 of her views, and no well stood anywhere
    p, said, notes, bridge, world, locked = watered(monkeypatch)
    p.step(scene(3, world, KEEPERS, gold=ENOUGH, peasants=1, **OPENED))
    assert len(wells_built(bridge)) == 1
    search = [s for s in bridge.searches() if s["mapper"] == 330][-1]
    assert (search["x"], search["y"]) == HOME
    decision = notes.of("decision")[-1]
    assert (decision["wanted"], decision["purpose"]) == ("BT_WELL", "fire_watch")
    line = [text for text in said if "baut Brunnen" in text][-1]
    assert "Zweck: Feuerwache für ihre Gebäude" in line


@pytest.mark.parametrize(
    "change",
    [
        {"gold": ENOUGH - 1},  # the gold for it is missing
        {"peasants": 0},  # no peasant is free: a well takes one as its fire watch
        {"buildings": dict(POST, **{"2:3": 1, "2:19": 1})},  # no market yet: her opening goes first
    ],
)
def test_no_well_before_her_opening_is_done_or_without_a_free_peasant_or_the_gold(
    monkeypatch, change
):
    p, said, notes, bridge, world, locked = watered(monkeypatch)
    castle = dict(dict(OPENED, gold=ENOUGH, peasants=1), **change)
    p.step(scene(3, world, KEEPERS, **castle))
    assert wells_built(bridge) == []


def test_a_part_of_her_castle_far_from_every_well_gets_a_well_of_its_own(monkeypatch):
    reach = run.layout.WELL_REACH
    near, far = (HOME[0] + reach, HOME[1]), (HOME[0], HOME[1] + reach + 1)
    hers = [(40, 2, 27, HOME[0], HOME[1], 0, 0), (41, 2, 3, near[0], near[1], 0, 0)]
    covered = dict(
        OPENED, buildings=dict(OPENED["buildings"], **{"2:27": 1}), gold=ENOUGH, peasants=1
    )
    covered["workers"] = dict(
        OPENED["workers"], **{"2:53": 1}
    )  # her well has its fire watch (unit type 53)
    # every building of hers has a well within reach: no second one
    p, said, notes, bridge, world, locked = watered(monkeypatch, hers)
    p.step(scene(3, world, KEEPERS, **covered))
    assert wells_built(bridge) == []
    # a hut one tile farther than that from her well, and a building of hers has burned: a well for it, looked for at
    # that hut
    p, said, notes, bridge, world, locked = watered(
        monkeypatch, hers + [(42, 2, 3, far[0], far[1], 0, 0)]
    )
    world.fires = {41}
    p.step(scene(3, world, KEEPERS, **covered))
    assert len(wells_built(bridge)) == 1
    search = [s for s in bridge.searches() if s["mapper"] == 330][-1]
    assert (search["x"], search["y"]) == far


def test_a_well_that_does_not_come_about_twice_in_a_row_is_left_for_the_game_month(monkeypatch):
    # she gives one building order at a time: a building that never comes about would hold every other one back
    p, said, notes, bridge, world, locked = watered(monkeypatch, order_ticks=10)
    castle = dict(OPENED, gold=ENOUGH, peasants=1)
    p.step(scene(3, world, KEEPERS, **castle))
    p.step(scene(20, world, KEEPERS, **castle))  # the first did not come about: the next place
    assert len(wells_built(bridge)) == 2 and "BT_WELL" not in p.no_place
    p.step(scene(40, world, KEEPERS, **castle))  # nor the second
    assert len(wells_built(bridge)) == 2 and "BT_WELL" in p.no_place
    gave_up = "ist ein Brunnen nicht entstanden. Sie fragt im nächsten Monat wieder danach."
    assert len([text for text in said if gave_up in text]) == 1
    p.step(scene(60, world, KEEPERS, **castle))
    assert len(wells_built(bridge)) == 2
    p.step(scene(MONTH + 1, world, KEEPERS, **castle))  # the next game month: asked again
    assert len(wells_built(bridge)) == 3


def test_a_well_that_came_about_starts_the_count_of_missed_wells_anew(monkeypatch):
    far = (HOME[0], HOME[1] + run.layout.WELL_REACH + 1)
    hut = (42, 2, 3, far[0], far[1], 0, 0)
    p, said, notes, bridge, world, locked = watered(monkeypatch, [hut], order_ticks=10)
    castle = dict(OPENED, gold=ENOUGH, peasants=1)
    p.step(scene(3, world, KEEPERS, **castle))
    p.step(scene(20, world, KEEPERS, **castle))  # her first well did not come about: the next place
    assert len(wells_built(bridge)) == 2
    second = wells_built(bridge)[1]
    world.buildings.append((40, 2, 27, second["x"], second["y"], 0, 0))  # the second one stands
    world.fires = {42}  # and her hut burns: a further well does not wait for her other buildings
    with_well = dict(castle, buildings=dict(OPENED["buildings"], **{"2:27": 1}))
    with_well["workers"] = dict(
        OPENED["workers"], **{"2:53": 1}
    )  # the well has its fire watch (unit type 53)
    p.step(
        scene(30, world, KEEPERS, **with_well)
    )  # ... and the hut far from it gets one of its own
    assert len(wells_built(bridge)) == 3
    p.step(
        scene(50, world, KEEPERS, **with_well)
    )  # that one did not come about - the first miss since
    assert len(wells_built(bridge)) == 4 and "BT_WELL" not in p.no_place


def test_her_line_about_enemies_at_her_keep_counts_only_the_men_sent_at_them():
    # a slave at her keep and two at a farm far from it, at the same view: two orders to defend, two reasons
    p, said, notes, bridge, world, locked = seated()
    farm = (HOME[0] + run.army.HOME_RADIUS + 15, HOME[1])  # out of sight of her keep
    world.buildings = [(45, 2, TABLE["BT_APPLEFARM"]["laufzeit"], farm[0], farm[1], 0, 0)]
    host = monks(4)
    p.step(scene(3, world, host))
    at_farm = [(700 + i, 1, 71, farm[0] + 3 + i, farm[1]) for i in range(2)]
    at_keep = [(710, 1, 71, HOME[0] - 4, HOME[1])]
    p.step(scene(4, world, host + at_farm + at_keep))
    assert bridge.attacks() == [([30], 710), ([32, 33], 700)]
    assert "Takt 4: Feinde an ihrem Bergfried (1). 1 von 4 Nahkämpfern greifen sie an." in said
    assert (
        "Takt 4: 2 Gegner von Platz 1 sind an ihren Gebäuden, abseits vom Bergfried. 2 von 4 ihrer Leute greifen sie an - "
        "so viele, wie nach ihrer Rechnung gewinnen, und für jeden einen, soweit sie reichen."
        in said
    )


# --- one reckoning for rations, ale and tax; ale and food from the market (25.12.2026, backlog #375) ---

FED = {"population": 150, "housing": 150, "popularity": 100, "food": 100}


def test_with_ale_for_all_she_goes_from_double_rations_to_normal_ones_and_says_what_is_left():
    # the table of 25.12.2026: with ale for all, normal rations and tax level 7 leave 0.56 gold a head and month - 84
    # for 150 people - and double rations with level 9 leave 0.32. `spare=2`: what double rations show in the game
    castle = dict(FED, rations=4, spare=2, ale=2, buildings=MARKET)
    p, said, notes, bridge, world = in_her_second_month(**castle)
    p.step(scene(2 * MONTH + 1, world, **castle))
    assert rations(bridge) == [2]
    assert "Nach ihrer Rechnung bleibt so am meisten Gold im Monat: +84 " in " ".join(said)
    assert orders(notes, "rations")[-1]["because"]["gold"] == 84


def test_without_ale_her_double_rations_stay():
    # -0.08 gold a head and month, and every other level leaves less
    castle = dict(FED, rations=4, spare=2, buildings=MARKET)
    p, said, notes, bridge, world = in_her_second_month(**castle)
    p.step(scene(2 * MONTH + 1, world, **castle))
    assert rations(bridge) == []


def test_ale_for_her_inns_is_bought_a_lot_at_a_time_and_not_again_before_it_shows(monkeypatch):
    p, said, notes, bridge, world, locked = comfortable(monkeypatch, known=POOR, order_ticks=50)
    rich = run.army.GOLD_RESERVE + 500
    guard = archers(ARCHERS_HOME)
    p.step(scene(3, world, guard, gold=rich, **CONTENT))
    assert bridge.buys() == [W.ALE]
    p.step(scene(4, world, guard, gold=rich, **CONTENT))  # the lot has not shown in her store yet
    assert bridge.buys() == [W.ALE]
    # it shows - and her inns have taken it all: with inns standing and none in her store, the next lot
    with_inns = dict(CONTENT, buildings=dict(CONTENT["buildings"], **{"2:22": 2}))
    p.step(scene(5, world, guard, gold=rich, wares={W.ALE: 5}, **with_inns))
    assert bridge.buys() == [W.ALE]
    p.step(scene(6, world, guard, gold=rich, **with_inns))
    assert bridge.buys() == [W.ALE, W.ALE]
    assert "Ihre 2 Schenken brauchen es, und im Lager liegt keines" in said[-1]
    # in her books a bought barrel is no harvest
    assert p.bought[W.ALE] == 10


def test_no_ale_is_bought_without_the_gold_beside_her_reserve_or_without_inns_that_pay(monkeypatch):
    guard = archers(ARCHERS_HOME)
    p, said, notes, bridge, world, locked = comfortable(monkeypatch)
    p.step(scene(3, world, guard, gold=run.army.GOLD_RESERVE + 99, **CONTENT))  # a lot costs 100
    assert bridge.buys() == []
    # an innkeeper who brings more elsewhere: no inn pays, and no ale is bought
    p, said, notes, bridge, world, locked = seated(table=COMFORT_TABLE, known={**MODEST, 13: 12.5})
    monkeypatch.setitem(COSTS, 22, 20)
    monkeypatch.setitem(GOLD_COSTS, 22, 100)
    p.step(scene(3, world, guard, gold=run.army.GOLD_RESERVE + 500, **CONTENT))
    assert W.ALE not in bridge.buys()


def test_with_an_empty_granary_she_buys_a_lot_of_the_cheapest_food_and_says_so():
    # Daniel 25.12.2026: "im notfall ... Essen kaufen"
    p, said, notes, bridge, world, locked = seated(order_ticks=50)
    castle = {"population": 30, "buildings": STOCKED, "gold": run.army.GOLD_RESERVE + 100}
    p.step(scene(3, world, food=0, **castle))
    assert bridge.buys().count(FRUIT) == 1
    assert (
        "Takt 3: Ihr Kornspeicher ist leer. Sie kauft Äpfel am Markt (8 Gold das Stück, 5 Stück). Zweck: %s."
        % (run.PURPOSE_TEXT["food"])
        in said
    )
    bought = orders(notes, "buy")[-1]
    assert (bought["ware"], bought["purpose"], bought["because"]["stock"]) == (FRUIT, "food", 0)
    p.step(scene(4, world, food=0, **castle))  # not again before it shows
    assert bridge.buys().count(FRUIT) == 1
    p.step(scene(5, world, food=5, **castle))  # food lies there: nothing to buy
    assert bridge.buys().count(FRUIT) == 1


@pytest.mark.parametrize(
    "change",
    [
        {"gold": 0},  # no gold beside her reserve
        {"buildings": {}},  # no market
        {"food": 1},  # her granary is not empty
    ],
)
def test_no_food_is_bought_while_her_granary_holds_some_or_she_cannot_pay(change):
    p, said, notes, bridge, world, locked = seated()
    castle = {"population": 30, "buildings": MARKET, "gold": run.army.GOLD_RESERVE + 100, "food": 0}
    p.step(scene(3, world, **dict(castle, **change)))
    assert FRUIT not in bridge.buys()


def test_hungry_is_what_her_farms_bring_against_what_her_people_eat_once_a_month_lies_behind_her():
    # since she sells her food down to 30 pieces a stock tells nothing: "hungry" by her stock would hold at every view
    castle = {"population": 100, "housing": 100, "popularity": 100, "food": 31, "buildings": MARKET}
    p, said, notes, bridge, world = in_her_second_month(**castle)
    with_ale = run.situation.read(view(MONTH + 5, ale=2, **castle), None, {2: HOME, 1: OTHER}, 2)
    without = run.situation.read(view(MONTH + 5, **castle), None, {2: HOME, 1: OTHER}, 2)
    # no whole month yet: 31 pieces do not last until a new farm bears
    assert p.food_brought is None and p.hungry(with_ale)
    p.step(
        scene(2 * MONTH + 1, world, **castle)
    )  # her stock stood still: her farms brought what was eaten (16)
    assert round(p.food_brought) == 16
    # with ale for all her household takes normal rations, and those her farms feed
    assert not p.hungry(with_ale)
    # without ale it would take double rations (32 pieces a month): her farms are too few for that
    assert p.hungry(without)
    p.food_brought = 15
    assert p.hungry(with_ale)


def test_without_a_market_her_double_rations_stay_also_with_ale():
    # food she cannot sell costs her nothing to eat: double rations and ale together carry the highest tax
    castle = dict(FED, rations=4, spare=2, ale=2)
    p, said, notes, bridge, world = in_her_second_month(**castle)
    p.step(scene(2 * MONTH + 1, world, **castle))
    assert rations(bridge) == []


def test_her_picture_names_what_her_food_gives_her_popularity():
    seen = run.situation.read(view(3, spare=2, ale=1), None, {2: HOME, 1: OTHER}, 2)
    assert (seen["food_part"], seen["ale"], seen["weekly_change_without_tax"]) == (2.0, 1.0, 3.0)


def test_a_market_that_takes_no_purchase_is_left_alone_for_the_game_month(monkeypatch):
    p, said, notes, bridge, world, locked = comfortable(monkeypatch, known=POOR)
    bridge.not_taken = {"spielbefehl": 1}
    rich = run.army.GOLD_RESERVE + 500
    guard = archers(ARCHERS_HOME)
    p.step(scene(3, world, guard, gold=rich, tax=7, **CONTENT))
    assert (
        orders(notes, "buy")[-1]["answer"] == "refused" and orders(notes, "buy")[-1]["number"] == 0
    )
    assert "Das Spiel nimmt den Kauf von Bier am Markt nicht an" in " ".join(said)
    asked = len(bridge.buys())
    p.step(
        scene(4, world, guard, gold=rich, tax=7, **CONTENT)
    )  # the same game month: she does not ask again
    assert len(bridge.buys()) == asked
    p.step(scene(MONTH + 1, world, guard, gold=rich, tax=7, **CONTENT))  # the next one: she does
    assert len(bridge.buys()) == asked + 1


# --- the sixth checker's findings in her starter (25.12.2026): T2 to T15 ---

PILE = [(15, 2, 138, 270, 2, 20, 48), (16, 2, 141, 270, 4, 4, 48), (17, 2, 138, 273, 6, 3, 48)]
# three parts of her stockpile as her record of team probe 31 shows them (tick 12084, place 2): wood, stone and iron,
# each (number, owner, x, y, ware, pieces, limit)
FULL = PILE + [(18, 2, 141, 273, 16, 3, 32)]  # and flour in the fourth: no part is free
FREE = PILE + [(18, 2, 141, 273, 0, 0, 0)]  # the fourth part is empty
STOCKPILE = TABLE["BT_STOCKPILE"]["mapper"]


def stocked(monkeypatch, parts, **more):
    """comfortable(), with the parts of her stockpile in the eye's list and her guard to lead (so she reads it)."""
    p, said, notes, bridge, world, locked = comfortable(monkeypatch, **more)
    world.parts = list(parts)
    return p, said, notes, bridge, world


def test_with_no_part_of_her_stockpile_free_she_buys_no_ale_and_builds_another_block(monkeypatch):
    # T2: with her four parts full she "bought" a lot at every view, nothing arrived, and no inn was ever built
    p, said, notes, bridge, world = stocked(monkeypatch, FULL, known=POOR)
    rich = run.army.GOLD_RESERVE + 500
    guard = archers(ARCHERS_HOME)
    p.step(scene(3, world, guard, gold=rich, **CONTENT))
    assert bridge.buys() == []
    # the block comes first, then what the rest of her wood pays for
    assert [b["mapper"] for b in bridge.builds()].count(STOCKPILE) == 1
    decision = notes.of("decision")[0]
    assert (decision["wanted"], decision["purpose"]) == ("BT_STOCKPILE", "goods_store")
    assert "Für Bier ist in ihrem Lager kein Feld frei" in " ".join(said)
    line = [text for text in said if "baut Lagerplatz" in text][0]
    assert "Zweck: Platz im Lager" in line
    # the search began a block's side beyond the part of her stockpile nearest to where her next woodcutter goes
    search = [s for s in bridge.searches() if s["mapper"] == STOCKPILE][-1]
    side, tree = TABLE["BT_STOCKPILE"]["b"], p.tree_with_room()
    part = hands.nearest(p.piles, tree)
    assert hands.distance((search["x"], search["y"]), part) == side
    assert hands.distance((search["x"], search["y"]), tree) == hands.distance(part, tree) - side


def test_another_block_is_looked_for_only_where_it_can_touch_one_of_hers(monkeypatch):
    # asked about the whole map, the game stood still for more than a second (team probe 40)
    p, _said, _notes, bridge, world = stocked(monkeypatch, FULL, known=POOR)
    guard, side = archers(ARCHERS_HOME), TABLE["BT_STOCKPILE"]["b"]
    p.step(scene(3, world, guard, gold=run.army.GOLD_RESERVE + 500, **CONTENT))
    searches = [s for s in bridge.searches() if s["mapper"] == STOCKPILE]
    farthest = max(run.hands.distance(at, (searches[-1]["x"], searches[-1]["y"])) for at in p.piles)
    assert searches and {s["r"] for s in searches} == {farthest + side}
    assert p.pile_reach(p.home) == side + max(run.hands.distance(at, p.home) for at in p.piles)
    # a block she has ordered counts like one that stands, and without any she looks as far as for everything else
    order = {"code": "BT_STOCKPILE", "place": (p.piles[0][0] + 40, p.piles[0][1])}
    p.orders.append(order)
    assert p.pile_reach(p.piles[0]) == 40 + side
    p.piles, p.orders = [], []
    assert p.pile_reach(p.home) == p.reach


def test_with_a_part_free_or_one_that_holds_ale_with_room_she_buys_and_builds_no_block(monkeypatch):
    rich = run.army.GOLD_RESERVE + 500
    guard = archers(ARCHERS_HOME)
    with_ale = PILE + [(18, 2, 141, 273, W.ALE, 0, 16)]
    for parts in (FREE, with_ale):
        p, said, notes, bridge, world = stocked(monkeypatch, parts, known=POOR)
        p.step(scene(3, world, guard, gold=rich, **CONTENT))
        assert bridge.buys() == [W.ALE]
        assert STOCKPILE not in [b["mapper"] for b in bridge.builds()]
    # a part that holds ale and is full to its limit has no room for a lot of five
    brimming = PILE + [(18, 2, 141, 273, W.ALE, 14, 16)]
    assert not run.layout.room_for([(W.ALE, 14, 16, (141, 273))], W.ALE, 5)
    assert run.layout.room_for([(W.ALE, 11, 16, (141, 273))], W.ALE, 5)
    assert run.layout.free_parts([(part[4], part[5], part[6], part[2:4]) for part in brimming]) == 0


def test_without_the_columns_of_her_stockpile_nothing_is_known_and_nothing_held_back(monkeypatch):
    # a bridge older than those columns, or a view without the list: she buys as before and builds no block
    p, said, notes, bridge, world, locked = comfortable(monkeypatch, known=POOR)
    rich = run.army.GOLD_RESERVE + 500
    p.step(scene(3, world, archers(ARCHERS_HOME), gold=rich, **CONTENT))
    assert p.slots is None and bridge.buys() == [W.ALE]
    assert run.layout.room_for(None, W.ALE, 5) and run.layout.free_parts(None) is None


def test_a_lot_of_ale_that_does_not_show_in_time_leaves_her_books_and_after_two_she_leaves_ale_for_the_month(
    monkeypatch,
):
    p, said, notes, bridge, world, locked = comfortable(monkeypatch, known=POOR, order_ticks=10)
    rich = run.army.GOLD_RESERVE + 500
    guard = archers(ARCHERS_HOME)
    p.step(scene(3, world, guard, gold=rich, **CONTENT))
    assert bridge.buys() == [W.ALE] and p.bought[W.ALE] == 5
    p.step(
        scene(20, world, guard, gold=rich, **CONTENT)
    )  # its time is over and none lies in her store
    assert p.bought[W.ALE] == 5 and bridge.buys() == [
        W.ALE,
        W.ALE,
    ]  # the first left her books, the second is in
    assert notes.of("outcome")[-1]["result"] == "not_arrived"
    p.step(scene(40, world, guard, gold=rich, **CONTENT))  # nor the second
    assert p.bought[W.ALE] == 0 and bridge.buys() == [W.ALE, W.ALE]
    assert "ist gekauftes Bier nicht in ihrem Lager angekommen" in said[-1]
    p.step(scene(60, world, guard, gold=rich, **CONTENT))
    assert bridge.buys() == [W.ALE, W.ALE]  # the same game month: she does not ask again
    p.step(scene(MONTH + 1, world, guard, gold=rich, **CONTENT))
    assert bridge.buys() == [W.ALE, W.ALE, W.ALE]


def test_a_lot_that_shows_in_her_store_starts_the_count_of_missed_lots_anew(monkeypatch):
    p, said, notes, bridge, world, locked = comfortable(monkeypatch, known=POOR, order_ticks=10)
    rich = run.army.GOLD_RESERVE + 500
    guard = archers(ARCHERS_HOME)
    p.step(scene(3, world, guard, gold=rich, **CONTENT))
    p.step(scene(20, world, guard, gold=rich, **CONTENT))  # one missed, the next ordered
    p.step(scene(25, world, guard, gold=rich, wares={W.ALE: 5}, **CONTENT))  # that one shows
    assert p.missed == {} and p.bought[W.ALE] == 5


def test_a_refused_lot_does_not_keep_her_from_buying_another_ware_in_that_game_month(monkeypatch):
    # T11: ale was asked first, and its refusal closed the market for everything that game month
    p, said, notes, bridge, world, locked = comfortable(monkeypatch, known=POOR)
    bridge.not_taken = {"spielbefehl": 1}
    rich = run.army.GOLD_RESERVE + 500
    guard = archers(ARCHERS_HOME)
    hungry = dict(
        CONTENT, food=0, tax=7
    )  # the tax stands as she wants it: her first command is a purchase
    p.step(scene(3, world, guard, gold=rich, **hungry))
    # food goes first: the one refusal of this stand-in hits it, and the ale behind it is bought all the same
    assert bridge.buys() == [FRUIT, W.ALE]
    assert p.shut == {FRUIT: 0}
    p.step(scene(4, world, guard, gold=rich, **hungry))
    assert bridge.buys() == [
        FRUIT,
        W.ALE,
    ]  # food is left for this game month, ale waits for its lot
    p.step(scene(MONTH + 1, world, guard, gold=rich, **hungry))
    assert bridge.buys()[2] == FRUIT


def test_rations_the_game_left_at_none_do_not_keep_her_from_buying_for_an_empty_granary():
    # T3: "none" stood, a few pieces lay in her store or none, and both conditions of her purchase failed for good
    p, said, notes, bridge, world, locked = seated()
    castle = {"population": 30, "buildings": STOCKED, "gold": run.army.GOLD_RESERVE + 100}
    p.step(scene(3, world, food=0, rations=0, **castle))
    assert p.rations == run.economy.NORMAL and bridge.buys().count(FRUIT) == 1


def test_without_a_harvest_her_household_buys_normal_rations_instead_of_starving_beside_her_gold():
    # T3, the checker's case: 100 people, no farm, a few pieces in her store, 20000 gold. Until 25.12.2026 "none" was
    # the only open level, and her popularity fell to 0
    E = run.economy
    s = {"rations": 2, "population": 100, "food": 5, "popularity": 98, "ale": 0}
    s.update(weekly_change_without_tax=0.0, food_part=0.0)
    level, tax, gold, by = E.household(s, False, 4, made=0, buy=8, gold=19800)
    # 16 pieces at 8 gold, less the low tax her popularity has room for (60 gold a month from 100 people). With that
    # tax her popularity falls a little on purpose, so no level "holds" and she takes the one that loses least
    assert (level, tax, by) == (E.NORMAL, E.LOW_TAX, "popularity") and round(gold) == 60 - 128
    # she buys up to normal rations and never beyond: extra and double rations stay closed
    assert E.household(dict(s, rations=4), False, 4, made=0, buy=8, gold=19800)[0] == E.NORMAL
    # without the gold for a month of normal rations: half rations, bought - her popularity falls least there
    assert E.household(s, False, 4, made=0, buy=8, gold=100)[0] == 1
    # without a market that sells: none, as before - nothing else is open
    assert E.household(s, False, 4, made=0, buy=0, gold=19800)[0] == 0
    # half of it her farms bring: only the other half is bought - eight pieces of her own at what the market
    # pays, eight at what it takes
    assert round(E.household(s, False, 4, made=8, buy=8, gold=19800)[2]) == 60 - (8 * 4 + 8 * 8)
    # while her stock holds a month of the level that stands, nothing is bought for it
    assert (
        round(E.household(dict(s, food=20), False, 4, made=0, buy=8, gold=19800)[2]) == 60 - 16 * 4
    )


def test_while_her_farms_bring_too_little_she_buys_only_for_an_empty_granary():
    # Daniel 30.12.2026: food is bought in an emergency alone, and her farms are what feeds her people
    castle = dict(population=100, housing=100, popularity=98, buildings=STOCKED, gold=5000)
    p, said, notes, bridge, world = in_her_second_month(food=3, **castle)

    def food_bought():
        return bridge.buys().count(FRUIT)  # beside it she may buy wood for a building

    p.step(scene(MONTH + 400, world, food=0, **castle))  # her store stands empty: a lot for it
    assert food_bought() == 1 and "Ihr Kornspeicher ist leer." in " ".join(said)
    p.step(scene(MONTH + 500, world, food=5, wares={FRUIT: 5}, **castle))  # it shows
    p.step(scene(2 * MONTH + 1, world, food=3, wares={FRUIT: 3}, **castle))
    # her farms brought nothing in that month: what came in was bought
    assert p.food_brought == 0 and p.rations == run.economy.NORMAL
    assert food_bought() == 1, "something lies there still"
    p.step(scene(2 * MONTH + 50, world, food=0, **castle))
    assert food_bought() == 2


def test_bought_food_is_no_harvest_also_when_it_comes_in_a_month_after_it_was_bought():
    # T4: with no farm at all her books said "17 pieces brought", and she was "not hungry"
    castle = dict(population=100, housing=100, popularity=98, buildings=STOCKED, gold=5000)
    # she bought a lot in the month she came in, and it is still awaited: it is bought in the month that has begun
    p, said, notes, bridge, world = in_her_second_month(food=0, **castle)
    assert p.bought[FRUIT] == 5
    p.step(scene(MONTH + 200, world, food=5, wares={FRUIT: 5}, **castle))  # it shows
    p.step(scene(2 * MONTH + 1, world, food=2, wares={FRUIT: 2}, **castle))
    assert p.food_brought == 0
    seen = run.situation.read(view(2 * MONTH + 5, **castle), None, {2: HOME, 1: OTHER}, 2)
    assert p.hungry(seen)


def test_her_line_says_what_she_chose_her_rations_by():
    # T13: "so bleibt am meisten Gold" stood there with -192 beside 0 - she had chosen by popularity
    castle = dict(FED, housing=200, rations=2, spare=0, popularity=80, buildings=MARKET)
    p, said, notes, bridge, world = in_her_second_month(**castle)
    # her farms brought plenty, so every level is open; her castle grows and her popularity has to climb
    p.step(scene(2 * MONTH + 1, world, **dict(castle, food=300)))
    assert p.fed_by == "popularity" and rations(bridge) == [4]
    line = [text for text in said if "stellt die Rationen" in text][-1]
    assert "So steigt ihre Beliebtheit am schnellsten" in line and "am meisten Gold" not in line


def test_an_inn_without_its_keeper_and_a_well_without_its_fire_watch_are_open_jobs():
    # T15: the peasant such a building waits for read as free, and the next workplace or the post took him
    W_ = run.works
    have = {W_.INN: 2, W_.WELL: 1, W_.HUT: 1}
    assert W_.open_jobs(have, {}) == 4
    assert W_.open_jobs(have, {36: 2, 53: 1, 3: 1}) == 0
    assert W_.open_jobs(have, {36: 1, 53: 1, 3: 1}) == 1


def test_a_small_castle_builds_no_inn_its_price_does_not_come_back(monkeypatch):
    # T7, and Daniel's match of 25.12.2026: her first inn stood at tick 794 with 14 people. One inn for 14 people
    # carries two tax levels more - 5.6 gold a month - and costs 180 gold and 2.8 a month for its ale
    p, said, notes, bridge, world, locked = comfortable(monkeypatch, known=POOR)
    small = dict(CONTENT, population=14, housing=20)
    rich = run.army.GOLD_RESERVE + 500
    p.step(scene(3, world, archers(ARCHERS_HOME), gold=rich, wares={W.ALE: 2}, **small))
    assert p.inns_due == 0 and 92 not in [b["mapper"] for b in bridge.builds()]
    assert W.ALE not in bridge.buys()  # and no ale for inns she does not build


def test_her_second_well_waits_for_her_other_buildings_unless_one_of_hers_has_burned(monkeypatch):
    # T8: three to four wells went out one after the other ahead of hovels, farms and workplaces
    far = (HOME[0], HOME[1] + run.layout.WELL_REACH + 1)
    hers = [(40, 2, 27, HOME[0], HOME[1], 0, 0), (42, 2, 3, far[0], far[1], 0, 0)]
    castle = dict(
        OPENED, buildings=dict(OPENED["buildings"], **{"2:27": 1}), gold=ENOUGH, peasants=1
    )
    castle["workers"] = dict(OPENED["workers"], **{"2:53": 1})
    # wood for a workplace, and a peasant free for it: that one first
    p, said, notes, bridge, world, locked = watered(monkeypatch, hers)
    p.step(scene(3, world, KEEPERS, wood=50, **castle))
    assert wells_built(bridge) == [] and len(bridge.builds()) == 1
    # the map has no place for anything else: the well
    p, said, notes, bridge, world, locked = watered(monkeypatch, hers)
    p.no_place.update(run.PLAN)
    p.step(scene(3, world, KEEPERS, wood=50, **castle))
    assert len(wells_built(bridge)) == 1


def test_a_building_she_finds_no_place_for_a_well_at_is_passed_over_for_the_game_month(monkeypatch):
    # T8: the search went on beyond the well's reach - the well stood, its building stayed uncovered, and the next
    # one was ordered at once: 20 wells in one game month for one hut
    far = (HOME[0], HOME[1] + run.layout.WELL_REACH + 1)
    hers = [(40, 2, 27, HOME[0], HOME[1], 0, 0), (42, 2, 3, far[0], far[1], 0, 0)]
    castle = dict(
        OPENED, buildings=dict(OPENED["buildings"], **{"2:27": 1}), gold=ENOUGH, peasants=1
    )
    castle["workers"] = dict(OPENED["workers"], **{"2:53": 1})
    p, said, notes, bridge, world, locked = watered(monkeypatch, hers, bridge=Bridge(free={330: 0}))
    world.fires = {42}  # her hut burns: the well for it does not wait
    p.step(scene(3, world, KEEPERS, **castle))
    asked = [s for s in bridge.searches() if s["mapper"] == 330]
    assert asked and max(s["r"] for s in asked) <= run.layout.WELL_REACH
    assert wells_built(bridge) == [] and p.dry == {far} and "BT_WELL" not in p.no_place
    p.step(scene(4, world, KEEPERS, **castle))
    assert len([s for s in bridge.searches() if s["mapper"] == 330]) == len(
        asked
    )  # not again this game month
    p.step(scene(MONTH + 1, world, KEEPERS, **castle))
    assert len([s for s in bridge.searches() if s["mapper"] == 330]) > len(asked)


def test_she_bakes_and_brews_nothing_herself_however_dear_ale_is(monkeypatch):
    # apples are the one food she grows, and the ale for her inns she buys (issue #413)
    dear = list(BUY_WORDS)
    dear[W.ALE] = 750
    monkeypatch.setattr(sys.modules[__name__], "BUY_WORDS", dear)
    p, _said, _notes, bridge, world, _locked = comfortable(
        monkeypatch, known={W.ALE: 90.0, W.BREAD: 80.0}
    )
    thirsty = dict(CONTENT, buildings=dict(CONTENT["buildings"], **{"2:22": 2}))
    thirsty["workers"] = dict(CONTENT["workers"], **{"2:36": 2})
    guard = archers(ARCHERS_HOME)
    p.step(scene(3, world, guard, gold=run.army.GOLD_RESERVE + 2000, **thirsty))
    assert W.ALE in bridge.buys()
    chains = {*run.works.CHAINS[W.ALE], *run.works.CHAINS[W.BREAD]}
    assert not chains & set(kinds_built(bridge))


# --- economy, step 2 (25.12.2026): a workshop only when its gold comes back; crossbows ---

SHOP_TABLE = (
    COMFORT_TABLE  # the table of the comfort tests: fletcher and poleturner are in every table
)
# gold enough for a workshop, however few people she has: its price, her cushion and what everybody costs who may still come
SHOP_GOLD = 10 * (100 + run.PER_HEAD * run.COMERS)  # more than she keeps back for anything
ARMED = {
    "2:3": 1,
    "2:19": 1,
    "2:11": 1,
    "2:26": 1,
    "2:8": 1,
}  # hut, granary, armoury, market and post stand
SHOP_HANDS = {"2:3": 1}


def test_a_workshop_her_books_know_to_bring_too_little_is_not_built_and_one_without_a_number_is_tried():
    # Daniel 25.12.2026 asked what the poleturners were for - 31 of them on one place, 140 gold
    # each, for 1 to 3 gold a worker and month. A poleturner costs 100 gold and 10 wood (at 4): by 2 gold a month
    # that comes back in 70 months, not in run.DURABLE_MONTHS
    rich = {"wood": 50, "peasants": 1, "food": 500, "gold": SHOP_GOLD}
    rich.update(LATER)
    guard = archers(ARCHERS_HOME)
    # every other chain brings one gold: by its worth alone the peasant would go to her spears
    poor_spears = {**dict.fromkeys(KNOWN, 1.0), W.SPEARS: 2.0}
    good_spears = {**poor_spears, W.SPEARS: 6.0}
    p, said, notes, bridge, world, locked = seated(known=poor_spears)
    assert not p.comes_back("BT_POLETURNER", W.SPEARS)
    # with a number that pays - 140 gold in 24 months takes 5.9 a month - it comes back
    p, said, notes, bridge, world, locked = seated(known=good_spears)
    assert p.comes_back("BT_POLETURNER", W.SPEARS)
    # without a number for the chain: its first workplace is a trial
    p, said, notes, bridge, world, locked = seated(known={})
    assert p.comes_back("BT_POLETURNER", W.SPEARS)
    # and in her choice: on a place 16 tiles from the wood and from the armoury a poleturner brings 3 gold a month,
    # and her reckoning names none, whatever her books say of the ones that stood elsewhere; beside both it does
    for known in (poor_spears, good_spears):
        p, said, notes, bridge, world, locked = seated(known=known)
        laid_out(p, way=(16, 16))
        p.step(scene(3, world, guard, buildings=ARMED, workers=SHOP_HANDS, **rich))
        assert "BT_POLETURNER" not in kinds_built(bridge)
        p, said, notes, bridge, world, locked = seated(known=known)
        laid_out(p)
        p.step(scene(3, world, guard, buildings=ARMED, workers=SHOP_HANDS, **rich))
        assert kinds_built(bridge) == ["BT_POLETURNER"]


def fletchers(world, count=2):
    """Fletchers of hers in the eye's list, each with the game's mark of it (uid)."""
    world.buildings = [(70 + i, 2, 12, HOME[0] + 10 + 5 * i, HOME[1], 0, 0) for i in range(count)]


def retools(bridge):
    """The game commands that set what a workshop makes: [building number, ware, uid] each."""
    sent = [c["spielbefehl"] for c in bridge.sent if "spielbefehl" in c]
    return [s["werte"] for s in sent if s["nr"] == hands.PRODUCE]


def test_her_fletchers_are_set_to_crossbows_only_when_her_selection_says_so():
    guard = archers(ARCHERS_HOME)
    castle = {"buildings": dict(ARMED, **{"2:12": 2}), "workers": {"2:3": 1, "2:4": 2}}
    # off: nothing is sent
    p, said, notes, bridge, world, locked = seated()
    fletchers(world)
    p.step(scene(3, world, guard, **castle))
    assert retools(bridge) == [] and not p.retool
    # on: one command for each fletcher, once - a round is one and a half pieces: 45 - 3 x 4 = 33 gold with crossbows,
    # 22.5 - 2 x 4 = 14.5 with bows.
    # This stand-in's list has no column for the game's mark of a building: it goes out as 0
    p, said, notes, bridge, world, locked = seated(retool=True)
    fletchers(world)
    p.step(scene(3, world, guard, **castle))
    assert retools(bridge) == [[70, W.CROSSBOWS, 0], [71, W.CROSSBOWS, 0]]
    line = [text for text in said if "stellt ihre Bogenmacher auf Armbrüste um" in text]
    assert (
        len(line) == 1
        and "lässt 33 Gold (Preis 30, 3 Holz zu 4)" in line[0]
        and "mit Bögen 14." in line[0]
    )
    order = orders(notes, "retool")[-1]
    told = (order["building"], order["ware"], order["purpose"], order["answer"])
    assert told == (71, W.CROSSBOWS, "income", "queued")
    p.step(scene(4, world, guard, **castle))
    assert len(retools(bridge)) == 2  # not again
    # a third fletcher comes: one command for him
    world.buildings.append((72, 2, 12, HOME[0] + 30, HOME[1], 0, 0))
    p.step(scene(5, world, guard, **dict(castle, buildings=dict(ARMED, **{"2:12": 3}))))
    assert [values[0] for values in retools(bridge)] == [70, 71, 72]


@pytest.mark.usefixtures("archers_due")
def test_a_halt_earlier_in_the_same_look_sends_no_command_to_her_workshops():
    p, said, notes, bridge, world, locked = seated(Bridge(unstamped_orders=("werbe",)), retool=True)
    fletchers(world)
    castle = {"buildings": dict(ARMED, **{"2:12": 2}), "workers": {"2:3": 1, "2:4": 2}}
    p.step(scene(3, world, gold=2000, peasants=10, **castle))
    assert p.stopped and orders(notes, "recruit")[0]["answer"] == "not_stamped"
    assert retools(bridge) == []


def test_a_command_for_a_workshop_the_game_refuses_ends_it_for_the_match():
    guard = archers(ARCHERS_HOME)
    castle = {"buildings": dict(ARMED, **{"2:12": 2}), "workers": {"2:3": 1, "2:4": 2}, "tax": 3}
    p, said, notes, bridge, world, locked = seated(
        Bridge(not_taken={"spielbefehl": 1}), retool=True
    )
    fletchers(world)
    p.step(scene(3, world, guard, **castle))
    assert len(retools(bridge)) == 1 and p.retool_off
    assert "Ihre Bogenmacher bauen in diesem Gefecht weiter Bögen." in " ".join(said)
    assert p.made_of(W.BOWS) == W.BOWS  # and she reckons with bows
    p.step(scene(4, world, guard, **castle))
    assert len(retools(bridge)) == 1


def test_no_fletcher_is_set_to_crossbows_where_a_bow_leaves_more(monkeypatch):
    # another balance: a round with bows leaves 14.5 gold. At 17 gold a piece crossbows leave 25.5 - 12 = 13.5 and at 18
    # they leave 15 - and what she orders and what she reckons with (made_of) go by the same rule
    castle = {"buildings": dict(ARMED, **{"2:12": 2}), "workers": {"2:3": 1, "2:4": 2}}
    for price, makes in ((17, W.BOWS), (18, W.CROSSBOWS)):
        words = list(SALE_WORDS)
        words[W.CROSSBOWS] = 5 * price  # the market's list has the price of five
        monkeypatch.setattr(sys.modules[__name__], "SALE_WORDS", words)
        p, said, notes, bridge, world, locked = seated(retool=True)
        fletchers(world)
        p.step(scene(3, world, archers(ARCHERS_HOME), **castle))
        assert p.prices[W.CROSSBOWS] == price and p.made_of(W.BOWS) == makes
        assert len(retools(bridge)) == (2 if makes == W.CROSSBOWS else 0)
    assert p.made_of(W.SPEARS) == W.SPEARS


def test_the_crossbows_of_her_fletchers_count_for_their_chain_at_the_crossbows_price():
    # a fletcher (unit type 4) and his armoury; in the month three crossbows and one bow came into her store
    castle = {"buildings": {"2:3": 1, "2:19": 1, "2:12": 1, "2:11": 1}}
    castle["workers"] = {"2:3": 1, "2:4": 1}
    p, said, notes, bridge, world, locked = seated(known={}, first=castle)
    quiet = dict(castle, peasants=0)
    p.step(scene(MONTH + 1, world, **quiet))
    p.step(scene(MONTH + 100, world, wares={W.CROSSBOWS: 3, W.BOWS: 1}, **quiet))
    p.step(scene(2 * MONTH + 1, world, wares={W.CROSSBOWS: 3, W.BOWS: 1}, **quiet))
    month = notes.of("month")[-1]
    # 3 x 30 and 1 x 15 gold, less the wood they took at the 1 gold the market pays: a round makes one and a half pieces
    # and takes three pieces of wood for crossbows, two for bows - 6 and 1.3
    assert month["made"]["bows"] == 4 and month["worth"]["bows"] == round(105 - 6 - 4 / 3, 1)


def test_whether_she_retools_is_read_from_her_selection_file(tmp_path):
    chosen = tmp_path / "ai.json"
    for text, wanted in (
        ('{"retool_fletchers": true}', True),
        ('{"retool_fletchers": false}', False),
        ('{"retool_fletchers": "yes"}', False),
        ("{}", False),
        ("not json", False),
    ):
        chosen.write_text(text, encoding="utf-8")
        assert run.retools(str(chosen)) is wanted
    # the file of this repo: on since Daniel's yes of 26.12.2026
    assert run.retools(run.SELECTION) is True


# --- her living quarter (25.12.2026): hovels, inns and the market stand apart from her stockpile ---


def test_a_hovel_is_looked_for_in_her_living_quarter_and_at_her_keep_while_she_does_not_know_her_stockpile():
    # Daniel 25.12.2026: hovels and inns must not stand at random around the keep, for room is scarce
    guard = archers(ARCHERS_HOME)
    full = {"population": 8, "housing": 8, "wood": 20, "buildings": {"2:3": 1, "2:19": 1}}
    hovel = TABLE["BT_HOVEL"]["mapper"]
    p, said, notes, bridge, world, locked = seated()
    world.buildings = [
        (15, 2, 10, HOME[0] + 8, HOME[1], 0, 0)
    ]  # her stockpile lies east of her keep
    p.step(scene(3, world, guard, **full))
    search = [s for s in bridge.searches() if s["mapper"] == hovel][-1]
    assert (search["x"], search["y"]) == (HOME[0] - run.layout.QUARTER_OFF, HOME[1])
    # a later view without the list of buildings: the quarter she found stays
    p.order = None
    p.step(scene(4, world, **full))
    search = [s for s in bridge.searches() if s["mapper"] == hovel][-1]
    assert (search["x"], search["y"]) == (HOME[0] - run.layout.QUARTER_OFF, HOME[1])
    # a castle whose stockpile she has never seen in a list: at her keep, as before
    p, said, notes, bridge, world, locked = seated()
    p.step(scene(3, world, **full))
    search = [s for s in bridge.searches() if s["mapper"] == hovel][-1]
    assert (search["x"], search["y"]) == HOME


def test_what_works_from_her_stockpile_is_not_sent_to_her_living_quarter():
    p, said, notes, bridge, world, locked = seated()
    p.piles = [(HOME[0] + 8, HOME[1])]
    there = (HOME[0] - run.layout.QUARTER_OFF, HOME[1])
    assert [p.site(code) for code in run.QUARTER if code in p.types] == [
        there
    ] * 2  # hovel and market
    assert p.site("BT_MILL") == (HOME[0] + 8, HOME[1]) and p.site("BT_MERCENARYPOST") == HOME


# --- economy, step 3 (25.12.2026): her start gold goes into her economy; she sells for her defence ---


def test_the_largest_army_an_enemy_has_had_in_the_field_is_kept_for_her_defence_reckoning():
    guard = archers(ARCHERS_HOME)
    p, said, notes, bridge, world, locked = seated()
    out = [
        (400 + i, 1, MONK, HOME[0] + 100 + i, HOME[1]) for i in range(5)
    ]  # five of his men away from his castle
    p.step(scene(3, world, guard + out, gold=3000))
    assert p.field_most == {1: {MONK: 5}}
    p.step(
        scene(4, world, guard + out[:2], gold=3000)
    )  # three of them are gone again: the five stay her measure
    assert p.field_most == {1: {MONK: 5}}
    p.step(scene(5, world, guard, gold=3000))
    assert p.field_most == {1: {MONK: 5}}


def test_when_an_army_comes_and_her_gold_is_short_she_sells_what_lies_in_her_store_and_says_so():
    # Daniel 19.10.2026, of the opening he won with: "alles verkauft um Einheiten auszubilden"
    guard = archers(ARCHERS_HOME)
    p, said, notes, bridge, world, locked = seated()
    p.keep[W.STONE] = 40  # the stone of her wall, which she keeps at other times
    castle = {"buildings": dict(MARKET, **POST), "peasants": 5, "wares": {W.STONE: 40}}
    # forty of his men, nearer to her keep than to any other: an army that comes at her
    army_ = [(400 + i, 1, MONK, HOME[0] + 60 + i % 12, HOME[1]) for i in range(40)]
    p.step(scene(3, world, guard, gold=run.army.GOLD_RESERVE + 50, **castle))
    assert bridge.sales() == []  # no army: the stone of her wall stays
    p.step(scene(4, world, guard + army_, gold=run.army.GOLD_RESERVE + 50, **castle))
    assert bridge.sales() == [W.STONE]
    assert "Sie verkauft, was im Lager liegt." in " ".join(said)


def test_which_chain_she_has_no_number_for_is_tried_first():
    # Daniel 25.12.2026 saw no quarry and no growth even after minutes - by the cheapest
    # building first, stone and iron came in her fifth and sixth game month
    offers = {
        W.IRON: {"code": "BT_IRONMINE", "wood": 20, "new": True},
        W.BREAD: {"code": "BT_WHEATFARM", "wood": 15, "new": True},
        W.STONE: {"code": "BT_QUARRY", "wood": 20, "new": True},
        W.SPEARS: {"code": "BT_POLETURNER", "wood": 10, "new": True},
        W.BOWS: {"code": "BT_FLETCHER", "wood": 20, "new": True},
    }
    prices = {W.IRON: 23.0, W.BREAD: 4.0, W.STONE: 7.0, W.SPEARS: 10.0, W.BOWS: 15.0}
    choose = run.works.choose

    def order(worths):
        """The chains in the order she would begin them, each once."""
        left, found = dict(offers), []
        while left:
            found.append(choose(left, worths, 500, dearest=prices)[1])
            del left[found[-1]]
        return found

    # with no number for any food her people's food goes first; then what lies in the map's ground, the dearer
    # ware first; then the workshops by what their ware sells for
    assert order({}) == [W.BREAD, W.IRON, W.STONE, W.BOWS, W.SPEARS]
    # she knows what her apples bring: no chain of food jumps the queue
    fed = {W.FRUIT: 5.0}
    assert order(fed) == [W.IRON, W.STONE, W.BOWS, W.SPEARS, W.BREAD]
    # a chain that is under trial already goes on before a new one begins
    assert choose(offers, fed, 500, trying=(W.SPEARS,), dearest=prices)[1] == W.SPEARS


# --- her watch (25.12.2026): she knows how units move from one view to the next ---


def test_she_says_that_an_army_is_heading_for_her_castle_once_she_has_to_begin_recruiting_against_it():
    guard = archers(ARCHERS_HOME)
    p, said, notes, bridge, world, locked = seated()

    def host(x):
        return [(400 + i, 1, MONK, x, HOME[1] + i) for i in range(6)]

    p.step(
        scene(3, world, guard + host(HOME[0] + 60))
    )  # her first list: nothing is known of how they move
    assert not [text for text in said if "hält auf ihre Burg zu" in text]
    p.step(
        scene(43, world, guard + host(HOME[0] + 58))
    )  # two tiles nearer in 40 ticks, straight at her keep
    line = [text for text in said if "hält auf ihre Burg zu" in text]
    assert line == [
        "Takt 43: Ein Heer von Platz 1 hält auf ihre Burg zu: 6 Kämpfer. Bei diesem Tempo steht es in rund 362 "
        "Takten vor ihrem Bergfried."
    ]
    p.step(scene(83, world, guard + host(HOME[0] + 56)))  # the same game month: not again
    assert len([text for text in said if "hält auf ihre Burg zu" in text]) == 1
    assert p.watch.moves[400] == (-0.05, 0.0)


def test_who_of_hers_has_stood_short_of_his_goal_for_long_is_idle_in_her_picture(monkeypatch):
    p, said, notes, bridge, world, locked = seated()
    read, idle = run.situation.read, []

    def seen(*told):
        idle.append((told[0]["tick"], read(*told)["idle"]))
        return read(*told)

    monkeypatch.setattr(run.situation, "read", seen)
    x, y = HOME[0], HOME[1] + 5
    held_up, walks = (30, 2, MONK, x, y, 1, x + 20, y), (31, 2, MONK, x, y, 101, x + 20, y)
    for tick in (3, 43, 83, 103):
        p.step(scene(tick, world, [held_up, walks]))
    assert idle == [(3, []), (43, []), (83, []), (103, [30])]


def test_a_new_match_begins_with_a_watch_that_knows_nothing():
    guard = archers(ARCHERS_HOME)
    p, said, notes, bridge, world, locked = seated()
    p.step(scene(3, world, guard))
    p.step(scene(43, world, guard))
    assert p.watch.moves
    before = p.watch
    p.new_match()
    assert p.watch is not before and p.watch.moves == {} and p.sightings == set()


# --- her buildings away from her keep (25.12.2026): her men and her shooters go out to them ---


def test_fighters_at_a_farm_of_hers_far_from_her_keep_are_attacked_and_her_shooters_go_with_her_men():
    # Daniel 25.12.2026: neither her archers nor her lord defended, and she had raised the archers for just that
    p, said, notes, bridge, world, locked = seated()
    farm = (HOME[0] + 70, HOME[1])
    world.buildings = [(45, 2, TABLE["BT_APPLEFARM"]["laufzeit"], farm[0], farm[1], 0, 0)]
    guard = archers(2)
    band = [(400 + i, 1, MONK, farm[0] + 3 + i, farm[1]) for i in range(2)]
    p.step(scene(3, world, monks(8) + guard + band))
    struck = bridge.attacks()
    assert [target for _units, target in struck] == [400] and len(struck[0][0]) < 8
    assert (
        "Takt 3: 2 Gegner von Platz 1 sind an ihren Gebäuden, abseits vom Bergfried. %d von 8 ihrer Leute greifen sie an - "
        "so viele, wie nach ihrer Rechnung gewinnen, und für jeden einen, soweit sie reichen."
        % len(struck[0][0])
    ) in said
    walked = [(units, tile) for units, tile in bridge.walks() if units == [60, 61]]
    reach = run.situation.RANGE[ARCHER]
    assert len(walked) == 1 and walked[0][1][0] == round(
        farm[0] + 3.5 - (reach - run.army.SALLY_MARGIN)
    )
    assert "Ihre 2 Schützen verlassen den Bergfried und rücken bis auf Schussweite" in " ".join(
        said
    )
    told = [o for o in orders(notes) if o.get("because", {}).get("reason") == "raid_at_home"]
    assert sorted(o["verb"] for o in told) == ["attack", "move"]
    # the same view again: nothing is said or sent twice
    sent = len(bridge.sent)
    lines = len(said)
    p.step(scene(4, world, monks(8) + guard + band))
    assert len(bridge.attacks()) == 1 and len(said) == lines and len(bridge.sent) >= sent


def test_a_place_that_leaves_the_match_or_loses_its_keep_gives_its_buildings_free():
    board = {}
    p, said, notes, bridge, world, locked = seated(board=board)
    world.buildings = his_houses((46, "BT_GRANARY", GRANARY_1))
    last = setting_off(p, world, monks(1) + slaves())
    assert list(board) == [2] and list(board[2]) == [46]
    p.leave()
    assert board == {}
    # the same for a keep that is lost, and for a new match
    p, said, notes, bridge, world, locked = seated(board=board)
    world.buildings = his_houses((46, "BT_GRANARY", GRANARY_1))
    last = setting_off(p, world, monks(1) + slaves())
    assert list(board) == [2] and list(board[2]) == [46]
    p.step(view(last + 1, keep=0))
    assert board == {}
    board[2] = {46: 0.9}
    p.new_match()
    assert board == {}


# --- the seventh checker's findings and the rules no test guarded (25.12.2026) ---


def column(first, x, count=6, owner=1):
    """So many men of a place in a column at x, level with her keep."""
    return [(first + i, owner, MONK, x, HOME[1] + i) for i in range(count)]


def test_how_units_move_is_reckoned_by_the_ticks_of_the_lists_not_of_the_views():
    # U16: the list is read some ticks after the view
    guard = archers(ARCHERS_HOME)
    p, said, notes, bridge, world, locked = seated()
    for tick, listed, x in ((3, 10, 60), (43, 80, 58)):
        seen = scene(tick, world, guard + column(400, HOME[0] + x))
        world.tick = listed
        p.step(seen)
    assert p.watch.moves[400] == (-2 / 70, 0.0)


def test_a_view_without_the_list_leaves_what_she_knows_of_their_moves():
    guard = archers(ARCHERS_HOME)
    p, said, notes, bridge, world, locked = seated()
    p.step(scene(3, world, guard + column(400, HOME[0] + 60)))
    world.broken = True
    with pytest.raises(
        ValueError
    ):  # she plays on without the list and says what is wrong with it (Seats)
        p.step(scene(43, world, guard + column(400, HOME[0] + 58)))
    world.broken = False
    # she lets run.BACK_OFF views pass after a list she could not read, then she asks again
    for tick, x in ((63, 57), (83, 56), (103, 55)):
        p.step(scene(tick, world, guard + column(400, HOME[0] + x)))
    assert run.BACK_OFF == 2 and p.watch.moves[400] == (-5 / 100, 0.0)


def test_nothing_is_said_of_an_army_still_far_off_or_on_its_way_home():
    guard = archers(ARCHERS_HOME)

    def lines(xs):
        p, said, notes, bridge, world, locked = seated()
        for tick, x in zip((3, 43), xs, strict=True):
            p.step(scene(tick, world, guard + column(400, x)))
        return p, [text for text in said if "hält auf ihre Burg zu" in text]

    # six men, 130 tiles off at a tile in 20 ticks: some 1800 ticks away, and she begins against six at 416
    p, said = lines((HOME[0] + 132, HOME[0] + 130))
    assert said == [] and run.situation.alarm(6) == 416
    # as near as the ones she speaks of, but walking home to their own castle
    towards_home = 2 if OTHER[0] > HOME[0] else -2
    p, said = lines((HOME[0] + 58, HOME[0] + 58 + towards_home))
    assert said == []


def test_the_men_against_one_army_are_set_aside_once():
    # U6: 1360 gold for 17 swordsmen, and the same 1360 again as her chest
    p, said, notes, bridge, world, locked = seated()
    men = {"purpose": "defence", "unit_type": SWORDSMAN, "missing": 17}
    guard = {"purpose": "raid", "unit_type": ARCHER, "missing": 2}
    price = 17 * run.army.PRICE[SWORDSMAN]
    picture = {"gold": 5000, "blind": True}
    free = 5000 - run.army.GOLD_RESERVE
    p.open_needs, p.chest_seen = [men], price
    assert p.gold_to_spare(picture) == free - price
    # the larger of the two, and what other needs cost beside it
    p.chest_seen = price + 80
    assert p.gold_to_spare(picture) == free - price - 80
    p.open_needs, p.chest_seen = [men, guard], 80
    assert p.gold_to_spare(picture) == free - price - 2 * run.army.PRICE[ARCHER]


def test_the_army_kept_for_her_defence_reckoning_is_the_one_that_takes_most_and_a_new_match_forgets_it():
    # U7: more heads that take fewer of hers do not push the harder army out
    p, said, notes, bridge, world, locked = seated()
    guard = archers(ARCHERS_HOME)
    hard = [(400 + i, 1, SWORDSMAN, HOME[0] + 100 + i, HOME[1]) for i in range(5)]
    many = [(500 + i, 1, ARCHER, HOME[0] + 100 + i, HOME[1]) for i in range(6)]
    p.step(scene(3, world, guard + many, gold=3000))
    assert p.field_most == {1: {ARCHER: 6}}
    p.step(scene(4, world, guard + hard, gold=3000))
    p.step(scene(5, world, guard + many, gold=3000))
    assert p.field_most == {1: {SWORDSMAN: 5}}
    p.new_match()
    assert p.field_most == {}


def test_a_lot_of_food_still_on_its_way_at_the_months_turn_is_taken_off_one_harvest_only():
    # U10: it was taken off the month that ended and off the one it came in
    castle = dict(population=100, housing=100, popularity=98, buildings=MARKET, gold=5000)
    p, said, notes, bridge, world = in_her_second_month(food=34, wares={FRUIT: 34}, **castle)
    late = 2 * MONTH - 20
    p.step(scene(late, world, food=33, wares={FRUIT: 33}, **castle))
    p.awaited[FRUIT], p.bought[FRUIT] = (33, late, 5), 5
    p.step(scene(2 * MONTH + 1, world, food=33, wares={FRUIT: 33}, **castle))
    # her people ate 16 pieces, and her store holds one less than a month before: her farms brought 15
    assert round(p.food_brought) == 15 and p.bought[FRUIT] == 5
    # a lot that has come is bought in the month that ends
    p, said, notes, bridge, world = in_her_second_month(food=34, wares={FRUIT: 34}, **castle)
    p.step(scene(late, world, food=33, wares={FRUIT: 33}, **castle))
    p.awaited[FRUIT], p.bought[FRUIT] = (33, late, 5), 5
    p.step(scene(2 * MONTH + 1, world, food=38, wares={FRUIT: 38}, **castle))
    assert round(p.food_brought) == 15 and not p.bought.get(FRUIT)


def test_wood_bought_just_before_the_months_turn_is_not_bought_again_and_is_no_harvest():
    p, said, notes, bridge, world, locked = seated(order_ticks=100)
    stands = dict(MARKET, **{"2:3": 1, "2:19": 1})
    idle = {"peasants": 1, "food": 50, "workers": {"2:3": 1}, "buildings": stands, **LATER}
    idle["gold"] = run.army.GOLD_RESERVE + 60
    guard = archers(ARCHERS_HOME)
    p.step(scene(MONTH - 10, world, guard, wood=2, **idle))
    assert bridge.buys() == [W.WOOD]
    p.step(scene(MONTH + 1, world, guard, wood=2, **idle))
    assert bridge.buys() == [W.WOOD] and p.bought == {W.WOOD: 5}
    assert p.on_the_way({W.WOOD: 2}, MONTH + 1) == {W.WOOD: 5}
    assert p.on_the_way({W.WOOD: 7}, MONTH + 1) == {} == p.on_the_way({W.WOOD: 2}, MONTH + 91)
    # her time for it is over: it did not come, and she buys again
    p.step(scene(MONTH + 200, world, guard, wood=2, **idle))
    assert bridge.buys() == [W.WOOD, W.WOOD]


def test_a_stockpile_block_that_does_not_come_about_gives_way_to_her_other_buildings(monkeypatch):
    # U11: 40 orders for a block at 40 views, and nothing else
    p, said, notes, bridge, world = stocked(monkeypatch, FULL, known=POOR, order_ticks=50)
    rich = run.army.GOLD_RESERVE + 500
    guard = archers(ARCHERS_HOME)
    for tick in range(3, 303, 60):
        p.step(scene(tick, world, guard, gold=rich, **CONTENT))
    ordered = [b["mapper"] for b in bridge.builds()]
    assert ordered.count(STOCKPILE) == run.WELL_TRIES and ordered[-1] != STOCKPILE
    line = "Zum %d. Mal in Folge ist ein weiterer Lagerplatz nicht entstanden." % run.WELL_TRIES
    assert line in " ".join(said)
    # in the next game month she asks again
    p.step(scene(MONTH + 1, world, guard, gold=rich, **CONTENT))
    p.step(scene(MONTH + 100, world, guard, gold=rich, **CONTENT))
    assert [b["mapper"] for b in bridge.builds()].count(STOCKPILE) > run.WELL_TRIES


def test_a_ware_that_finds_no_room_calls_for_a_block_and_a_map_without_a_place_for_one_does_not_hold_her_up(
    monkeypatch,
):
    p, said, notes, bridge, world = stocked(monkeypatch, FREE, known=POOR)
    p.slots = [(W.WOOD, 20, 48, (1, 1)), (0, 0, 0, (2, 2))]
    p.no_room = False
    assert not p.pile_due()
    p.no_room = True  # a part is free, but the ware she wanted to buy found none
    assert p.pile_due()
    p, said, notes, bridge, world = stocked(monkeypatch, FULL, known=POOR)
    p.no_place.add("BT_STOCKPILE")
    guard = archers(ARCHERS_HOME)
    p.step(scene(3, world, guard, gold=run.army.GOLD_RESERVE + 500, **CONTENT))
    assert STOCKPILE not in [s["mapper"] for s in bridge.searches()] and bridge.builds()


def test_slaves_with_torches_are_no_army_and_she_sells_nothing_she_keeps_for_them():
    # U13: "Auf sie kommt ein Heer zu" and the stone of her wall sold, for three slaves
    p, said, notes, bridge, world, locked = seated()
    p.keep[W.STONE] = 40
    farm = (HOME[0] + run.army.HOME_RADIUS + 15, HOME[1])  # where no shooter at her keep has them
    world.buildings = [(45, 2, TABLE["BT_APPLEFARM"]["laufzeit"], farm[0], farm[1], 0, 0)]
    castle = {"buildings": dict(MARKET, **POST), "peasants": 5, "wares": {W.STONE: 40}}
    torches = [(400 + i, 1, 71, farm[0] + 3 + i, farm[1]) for i in range(3)]
    p.step(scene(3, world, archers(8) + torches, gold=run.army.GOLD_RESERVE + 50, **castle))
    assert [need["purpose"] for need in p.open_needs] == ["defence"]
    assert bridge.sales() == [] and "Sie verkauft, was im Lager liegt." not in " ".join(said)


def test_she_sells_in_need_only_while_her_gold_beyond_her_reserve_does_not_pay_the_men():
    guard = archers(ARCHERS_HOME)
    army_ = [(400 + i, 1, MONK, HOME[0] + 60 + i % 12, HOME[1]) for i in range(40)]
    castle = {"buildings": dict(MARKET, **POST), "peasants": 0, "wares": {W.STONE: 40}}
    p, said, notes, bridge, world, locked = seated()
    p.keep[W.STONE] = 40
    p.step(scene(3, world, guard + army_, gold=20000, **castle))
    need = next(need for need in p.open_needs if need["purpose"] == "defence")
    price = need["missing"] * run.army.PRICE[need["unit_type"]]
    for beyond, sales in ((price, []), (price - 1, [W.STONE])):
        p, said, notes, bridge, world, locked = seated()
        p.keep[W.STONE] = 40
        p.step(scene(3, world, guard + army_, gold=run.army.GOLD_RESERVE + beyond, **castle))
        assert bridge.sales() == sales


def test_two_places_of_hers_share_one_list_of_the_buildings_their_slaves_go_at():
    # U19: with a list for each place both went at the same buildings again - what Daniel saw
    made = []

    def make(place, how, speak):
        made.append(seated()[0])
        return made[-1]

    table = run.Seats(make, lambda text: None, None, [1])
    table.seat(1, "told")
    table.seat(2, "shown")
    first, second = table.players[1], table.players[2]
    assert first is not second and first.board is second.board is table.board
    assert (
        first.roads is second.roads is table.roads
    )  # and one map of ways: the game stands still while it is read


def test_her_slaves_stay_at_their_house_at_the_next_view_though_it_stands_in_the_shared_list():
    # U19: her own claims read as another place's, and every slave changed his building at every view
    board = {}
    p, said, notes, bridge, world, locked = seated(board=board)
    world.buildings = his_houses((45, "BT_GRANARY", GRANARY_1), (46, "BT_MARKETPLACE", MARKET_1))
    last = setting_off(p, world, monks(1) + slaves())
    station = GRANARY_1
    for tick in (last + 1, last + 2, last + run.raid.AGAIN, last + run.raid.AGAIN + 1):
        walking = [unit + (101, *station) for unit in slaves()]
        p.step(scene(tick, world, monks(1) + walking))
        assert sorted(board[2]) == [45] and set(p.council.raids.goals.values()) == {45}
        station = on_raid(notes)[-1][1]
    assert [why for _verb, _where, why, _men in on_raid(notes)] == ["sets_out", "raid_covers"]


def test_what_a_workshop_costs_counts_its_wood_and_its_whole_crew():
    # U19: two of the three numbers were tested by nothing. A poleturner: 100 gold and 10 wood at 4
    p, said, notes, bridge, world, locked = seated(known={**KNOWN, W.SPEARS: 5.0})
    assert 5.0 * run.DURABLE_MONTHS > 100 and not p.comes_back("BT_POLETURNER", W.SPEARS)
    p, said, notes, bridge, world, locked = seated(known={**KNOWN, W.STONE: 3.0})
    p.price["BT_QUARRY"] = {"gold": 100, "wood": 20, "stone": 0, "iron": 0, "pitch": 0}
    assert p.comes_back("BT_QUARRY", W.STONE)  # three men at 3 gold for 24 months: 216 against 180


def test_an_innkeeper_costs_nothing_while_a_peasant_has_no_other_work(monkeypatch):
    dear = {**POOR, W.FRUIT: 40.0}  # a farmer brings so much that no inn pays while one could work
    p, said, notes, bridge, world, locked = comfortable(monkeypatch, known=dear)
    seen = scene(3, world, gold=run.army.GOLD_RESERVE + 500, **CONTENT)
    picture = run.situation.read(seen, None, {2: HOME, 1: OTHER}, 2)
    counted_ = run.economy.counted(picture, seen, 2, p.types)
    assert run.growth.free(counted_) > 0
    p.comforts(picture, counted_, False)
    assert p.inns_due == 0
    p.comforts(picture, counted_, True)
    assert p.inns_due > 0


def test_an_innkeeper_costs_what_the_next_man_brings_and_not_the_best_chain(monkeypatch):
    dear = {**POOR, W.FRUIT: 40.0}  # source: made up for these tests
    p, said, notes, bridge, world, locked = comfortable(monkeypatch, known=dear)
    seen = scene(3, world, gold=run.army.GOLD_RESERVE + 500, **CONTENT)
    picture = run.situation.read(seen, None, {2: HOME, 1: OTHER}, 2)
    counted_ = run.economy.counted(picture, seen, 2, p.types)
    due = {}
    for brings in (0.0, 40.0):  # source: made up for these tests
        p.next_brings = brings
        p.comforts(picture, counted_, False)
        due[brings] = p.inns_due
    assert due[0.0] > 0 and due[40.0] == 0


def test_no_food_is_bought_while_she_has_settled_on_no_rations():
    p, said, notes, bridge, world, locked = seated()
    empty = {"food": 0, "population": 100, "rations": 2}
    p.rations = 0
    assert p.food_lots(empty) == 0
    p.rations = run.economy.NORMAL
    assert p.food_lots(empty) == 1


def test_food_is_bought_with_the_gold_beyond_her_reserve_only():
    for beyond, bought in ((39, []), (40, [FRUIT])):  # a lot: five pieces at 8 gold
        p, said, notes, bridge, world, locked = seated()
        castle = {"population": 30, "buildings": STOCKED, "food": 0}
        p.step(scene(3, world, gold=run.army.GOLD_RESERVE + beyond, **castle))
        assert bridge.buys() == bought


def test_her_living_quarter_stays_where_it_was_when_her_stockpile_grows():
    p, said, notes, bridge, world, locked = seated()
    p.home, p.piles = HOME, [(HOME[0] + 8, HOME[1])]
    first = p.living_quarter()
    assert first == (HOME[0] - run.layout.QUARTER_OFF, HOME[1])
    # a further block on the other side, nearer to her keep: her houses do not move to the first block's side
    p.piles = [(HOME[0] + 8, HOME[1]), (HOME[0] - 6, HOME[1])]
    assert p.living_quarter() == first


def test_bought_wood_that_came_and_was_built_with_is_not_on_its_way_any_more_at_the_months_turn():
    stands = dict(MARKET, **{"2:3": 2, "2:19": 1})
    castle = {"peasants": 1, "food": 50, "workers": {"2:3": 2}, "buildings": stands, **LATER}
    first = {key: castle[key] for key in ("workers", "buildings")}
    p, said, notes, bridge, world, locked = seated(order_ticks=700, known={}, first=first)
    guard, spare = archers(ARCHERS_HOME), run.army.GOLD_RESERVE + 60
    p.step(scene(MONTH + 1, world, guard, wood=2, gold=200, **castle))
    p.step(scene(MONTH + 300, world, guard, wood=2, gold=spare, **castle))
    assert bridge.buys() == [W.WOOD]
    p.step(
        scene(MONTH + 340, world, guard, wood=7, gold=200, **castle)
    )  # it shows, and she builds with it
    assert p.wood_built == 5 and p.bought_at is None
    p.step(scene(2 * MONTH + 1, world, guard, wood=2, gold=200, **castle))
    # two woodcutters brought nothing in that month, and nothing is carried into the next one
    assert p.sums.get(W.WOOD) in (None, [0]) and p.bought == {}


def test_a_purchase_on_its_way_does_not_make_the_months_harvest_smaller():
    stands = dict(MARKET, **{"2:3": 2, "2:19": 1})
    castle = {"peasants": 0, "food": 50, "workers": {"2:3": 2}, "buildings": stands, "gold": 200}
    first = {key: castle[key] for key in ("workers", "buildings")}
    p, said, notes, bridge, world, locked = seated(order_ticks=100, known={}, first=first)
    guard, late = archers(ARCHERS_HOME), 2 * MONTH - 10
    p.step(scene(MONTH + 1, world, guard, wood=2, **castle))
    p.step(scene(late, world, guard, wood=10, **castle))  # her two woodcutters brought eight pieces
    p.bought_at, p.bought = (10, late, 5), {W.WOOD: 5}
    p.step(scene(2 * MONTH + 1, world, guard, wood=10, **castle))
    assert p.sums[W.WOOD] == [4.0] and p.bought == {W.WOOD: 5}


def test_the_wood_is_reckoned_once_as_long_as_nothing_changes(monkeypatch):
    # a go of several buildings asks at every one of them
    p, said, notes, bridge, world, locked = seated(first={"buildings": TOWN})
    looks, wood = [], run.forest.Forest
    monkeypatch.setattr(run.forest, "Forest", lambda *a: looks.append(a[2]) or wood(*a))
    p.woods_seen = None
    first = p.tree_with_room()
    assert [p.tree_with_room(), p.tree_with_room()] == [first, first] and len(looks) == 1
    p.orders.append({"code": "BT_WOODCUTTERSHUT", "place": (90, 90), "tick": 5, "count": 1})
    p.tree_with_room()
    assert len(looks) == 2 and looks[-1] == run.layout.hut_doors([(90, 90)])
    p.full_trees.add(first)
    assert p.tree_with_room() != first and len(looks) == 2


@pytest.mark.parametrize(
    "listed, counted, late, stands",
    [
        (
            [(150, 90)],
            1,
            False,
            True,
        ),  # there, and the view counts it: its wood is gone from the store
        (
            [(150, 90)],
            0,
            False,
            False,
        ),  # in the list, which is younger than the view: at the next one
        (
            [(150, 90)],
            0,
            True,
            True,
        ),  # the view counts it no more (torn down since), its time is over
        (
            [(151, 90)],
            1,
            False,
            False,
        ),  # another one of its kind, beside the place she ordered it for
        ([], 1, False, False),  # the view counts one, the list has none yet
        (None, 2, False, True),  # no list at this view: the view's own number has to do
        (None, 1, False, False),
    ],
)
def test_an_order_stands_when_the_list_has_it_on_its_tile_and_the_view_counts_it(
    listed, counted, late, stands
):
    p, said, notes, bridge, world, locked = seated(first={"buildings": TOWN}, order_ticks=30)
    order = {"code": "BT_APPLEFARM", "place": (150, 90), "tick": 100, "count": 2}
    p.corners = None if listed is None else {32: set(listed)}
    now = view(131 if late else 120, buildings={"2:32": counted})
    assert p.stands(now, order) is stands


# --- rules of the opening that no test had noticed when they were broken on purpose (25.12.2026) ---


def test_the_door_of_a_building_she_has_ordered_stays_free_like_those_that_stand():
    p, said, notes, bridge, world, locked = seated()
    p.orders = [{"code": "BT_WOODCUTTERSHUT", "place": (200, 200), "tick": 2, "count": 1}]
    p.doors, p.built = {(101, 101)}, []
    fits = p.allowed("BT_HOVEL")
    assert not fits((200, 203))  # the tile in front of the door of her hut to come
    assert not fits((100, 100))
    assert fits((210, 203))


def test_the_time_of_an_order_runs_from_the_tick_the_game_took_it():
    # 181 of 830 build orders of 25.12.2026 reached the game more than 30 ticks after the view she decided at
    class Late(Bridge):
        def reply(self, c):
            return [line.replace("BAUE Tick 1:", "BAUE Tick 23:") for line in super().reply(c)]

    p, said, notes, bridge, world, locked = seated(bridge=Late(), order_ticks=5)
    castle = {"wood": 3, "buildings": TOWN}
    p.step(scene(3, world, **castle))
    p.step(scene(28, world, **castle))
    assert len(p.orders) == len(bridge.builds()) == 1 and not p.bad
    p.step(scene(29, world, **castle))
    assert len(p.bad) == 1


def test_a_trial_the_game_refuses_has_not_begun():
    p, said, notes, bridge, world, locked = seated(
        bridge=Bridge(refuse=1), world=with_deposits(World()), known={W.WOOD: 1.0, W.FRUIT: 12.8}
    )
    stands = dict(MARKET, **{"2:3": 1, "2:19": 1, "2:32": 1})
    castle = dict(LATER, buildings=stands, workers={"2:3": 1, "2:13": 1}, food=50, peasants=1)
    p.step(scene(3, world, monks(1), wood=50, **castle))
    assert notes.of("decision")[-1]["because"]["why"] == "trial" and p.trial_month is None
    p.step(scene(4, world, monks(1), wood=50, **castle))
    assert notes.of("decision")[-1]["because"]["why"] == "trial" and p.trial_month == 0
    assert len(bridge.builds()) == 2


def test_wood_is_bought_for_the_buildings_of_a_go_that_pay_and_not_for_the_one_after_them():
    # a hovel she cannot go on without; a farm whose worker brings a fifth of a gold a month never pays its 20 gold
    p, said, notes, bridge, world, locked = seated(known=dict.fromkeys(KNOWN, 0.2))
    castle = settled(population=40, peasants=1, food=50, gold=run.army.GOLD_RESERVE + 500)
    p.step(scene(3, world, archers(ARCHERS_HOME), wood=2, **castle))
    assert orders(notes, "buy")[0]["because"]["buildings"] == {"BT_HOVEL": 1}
    assert bridge.buys() == [W.WOOD]


def test_no_more_wood_is_bought_than_finds_room_in_her_stockpile():
    # what finds no part to lie in is lost: a part takes 48 pieces of wood, and of one kind only
    for wood, lots in ((37, 2), (44, 0)):
        world = World()
        parts = [(W.WOOD, wood, 48), (W.STONE, 48, 48), (W.ALE, 9, 16), (W.IRON, 48, 48)]
        world.parts = [
            (80 + i, 2, 143 + 3 * (i % 2), 135 + 3 * (i // 2)) + part
            for i, part in enumerate(parts)
        ]
        p, said, notes, bridge, world, locked = seated(world=world)
        p.no_place.add(run.STOCKPILE)
        castle = settled(peasants=12, food=50, gold=run.army.GOLD_RESERVE + 900)
        p.step(scene(3, world, archers(ARCHERS_HOME), wood=2, **castle))
        assert bridge.buys() == [W.WOOD] * lots, wood


def test_the_gold_for_the_food_of_an_empty_granary_buys_no_wood():
    p, said, notes, bridge, world, locked = seated(order_ticks=50)
    either = run.army.GOLD_RESERVE + 40  # a lot of apples costs 40, a lot of wood 20
    castle = settled(peasants=1, food=0, gold=either)
    p.step(scene(3, world, archers(ARCHERS_HOME), wood=2, **castle))
    assert bridge.buys() == [FRUIT]


def test_wood_that_an_open_order_will_take_does_not_look_like_the_wood_she_bought():
    p, said, notes, bridge, world, locked = seated(order_ticks=50)
    castle = settled(peasants=2, food=50, gold=run.army.GOLD_RESERVE + 60)
    # wood for one farm; for the second she buys. At the next view neither has shown
    for tick in (3, 4):
        p.step(scene(tick, world, archers(ARCHERS_HOME), wood=7, **castle))
    assert kinds_built(bridge) == ["BT_APPLEFARM"] and bridge.buys() == [W.WOOD]


def test_no_wood_is_bought_for_a_building_the_map_has_no_place_for():
    # the first probe match of her new opening (26.12.2026, place 3, tick 2428): 40 wood for 160 gold, for eight apple
    # farms she then found no ground for - she built nine woodcutters' huts with it
    bridge = Bridge(free={FARM["mapper"]: 0})
    p, said, notes, bridge, world, locked = seated(bridge=bridge)
    castle = settled(peasants=4, food=50, gold=run.army.GOLD_RESERVE + 500)
    p.step(scene(3, world, archers(ARCHERS_HOME), wood=2, **castle))
    listed = [order["because"]["buildings"] for order in orders(notes, "buy")]
    assert listed and not [names for names in listed if "BT_APPLEFARM" in names]
    assert "BT_APPLEFARM" in p.no_place
    assert [line for line in said if "keinen weiteren freien Platz für Apfelplantage" in line]


def test_a_list_to_buy_wood_for_that_finds_no_place_ends_after_a_few_searches(monkeypatch):
    # nothing has a place on this map: as many kinds of building as she may search for at one view, and no more
    castle = settled(population=40, peasants=9, food=50, gold=run.army.GOLD_RESERVE + 900)
    asked = {}
    for most in (1, 2, 5):
        monkeypatch.setattr(run, "SEARCHES", most)
        p, said, notes, bridge, world, locked = seated(bridge=Bridge(free=0))
        before = set(p.no_place)
        p.step(scene(3, world, archers(ARCHERS_HOME), wood=0, **castle))
        assert bridge.buys() == [] and bridge.builds() == []
        # one search for a hut looks at several trees (hut_place)
        asked[most] = len(p.no_place - before) + bool(p.full_trees)
    assert asked == {1: 1, 2: 2, 5: 3}  # an apple farm, a hut, a house: there is no more she wants


def test_the_wood_of_her_busiest_month_is_kept_after_a_quiet_one():
    # the first probe match of her new opening (26.12.2026, place 2): 130 wood sold at 1 gold after a quiet month, 100
    # bought at 4 at the next month's start
    p, said, notes, bridge, world, locked = seated()
    p.step(scene(3, world, wood=50))
    built = p.wood_built
    assert built == 46
    p.step(scene(4, world, wood=4, buildings=dict(TOWN, **{"2:3": 4})))
    quiet = {"population": 30, "housing": 42, "buildings": AFTER_OPENING, "workers": STAFF}
    for month in (1, 2, 3):
        p.step(scene(month * MONTH + 1, world, wood=built, **quiet))
        assert p.wood_most == built and bridge.sales() == [], month


def test_a_second_lot_of_wood_is_not_sold_before_the_first_is_off_her_store():
    # ... also while an order is open, whose wood lies in the store the eye shows
    p, said, notes, bridge, world, locked = seated(order_ticks=50)
    p.wood_most = 0  # a month behind her in which she built nothing
    castle = settled(peasants=1, food=30)
    for tick in (3, 4, 5):
        p.step(scene(tick, world, monks(1), wood=60, **castle))
    assert kinds_built(bridge) == ["BT_APPLEFARM"] and bridge.sales().count(W.WOOD) == 1


def test_the_wood_of_an_order_that_is_open_at_the_months_end_counts_for_the_next_month():
    p, said, notes, bridge, world, locked = seated()
    p.step(scene(MONTH - 1, world, wood=3, buildings=TOWN))
    assert p.wood_built == 3
    p.step(scene(MONTH + 1, world, wood=3, buildings=TOWN))
    assert len(p.orders) == 1 and (p.wood_built, p.wood_most) == (3, 0)


def test_no_pit_is_dug_while_an_order_is_open_or_before_her_opening_stands():
    for orders_open, opening, dug in (([], False, 1), (["one"], False, 0), ([], True, 0)):
        p, said, notes, bridge, world, castle = ringed()
        view_now = scene(8, world, KEEPERS, wood=6, **castle)
        units = run.situation.units_seen(
            run.record.tables.table(world("lagebild.txt"), run.record.tables.UNIT_COLUMNS)[1], 2
        )
        picture = run.situation.read(view_now, units, {2: HOME, 1: OTHER}, 2)
        p.orders, p.opening = list(orders_open), opening
        p.pits(8, picture, STORE, GRANARY["b"], False)
        assert len(pit_orders(bridge)) == dug, (orders_open, opening)


GROWING = {"population": 30, "housing": 42, "food": 500, "peasants": 1}  # her opening is under way


def test_while_her_opening_is_under_way_neither_a_well_nor_an_inn_is_built(monkeypatch):
    # in Daniel's matches of 25.12.2026 an inn, wells and mines took the wood of her second to tenth hut
    stands, workers = dict(MARKET, **{"2:3": 1, "2:19": 1}), {"2:3": 1}
    castle = dict(GROWING, buildings=stands, workers=workers, gold=run.army.GOLD_RESERVE + 500)
    p, said, notes, bridge, world, locked = watered(monkeypatch)
    p.step(scene(3, world, KEEPERS, wood=3, **castle))
    assert orders(notes, "buy")[0]["because"]["buildings"].get("BT_HOVEL")  # what comes first
    assert wells_built(bridge) == [] and p.well_at is None
    p, said, notes, bridge, world, locked = comfortable(monkeypatch, known=POOR)
    plenty = dict(castle, wood=50, wares={W.ALE: 2}, popularity=100, spare=2)
    p.step(scene(3, world, KEEPERS, **plenty))
    assert bridge.builds() and 92 not in [b["mapper"] for b in bridge.builds()]
    assert p.inns_due == 0


def test_while_the_trees_of_her_farms_ripen_her_opening_counts_as_standing(monkeypatch):
    p, said, notes, bridge, world, locked = watered(monkeypatch)
    rich = run.army.GOLD_RESERVE + 500
    p.step(scene(3, world, KEEPERS, gold=rich, **farming(world, [1])))
    assert not p.opening and len(wells_built(bridge)) == 1


def test_a_well_ends_the_list_she_buys_wood_for(monkeypatch):
    # which corner of her castle the next one covers she knows when this one has its place
    p, said, notes, bridge, world, locked = watered(monkeypatch)
    p.no_place.update(code for code in WELL_TABLE if code not in ("BT_WELL", "BT_HOVEL"))
    castle = settled(population=40, peasants=3, food=50, gold=run.army.GOLD_RESERVE + 500)
    p.step(scene(3, world, KEEPERS, wood=2, **castle))
    assert orders(notes, "buy")[0]["because"]["buildings"] == {"BT_HOVEL": 1, "BT_WELL": 1}


def test_a_new_shooter_is_sent_to_her_keep_with_the_first_word_and_the_others_with_a_walk():
    p, said, notes, bridge, world, locked = seated()
    handed, order = [], p.hands.order
    p.hands.order = lambda orders: handed.extend(orders) or order(orders)
    post = (HOME[0] + 9, HOME[1] + 16)
    new = (61, 2, ARCHER, *post, 105, *post)  # source: situation.py RALLYING
    p.step(scene(3, world, [*archers(1), new]))
    assert {(tuple(units), what) for units, what, _aim in handed} == {
        ((60,), "walk"),
        ((61,), "first"),
    }


@pytest.mark.parametrize(("idle", "spread"), [(True, False), (False, True)])
def test_while_gold_lies_idle_a_strike_is_not_held_back_by_how_long_lords_stood(
    monkeypatch, idle, spread
):
    """The worth of his lord is spread over the time the lords of her recorded matches stood so that her castle gets its gold first.
    When there is more than it can use, that holds back nothing but the men: against a Saladin with 40,000 gold he fell at tick 21,247
    with it and at 13,330 without (belege/2026-12-31_augen, saladin1 and saladin3)."""
    p, *_rest = seated()
    p.idle = idle
    monkeypatch.setattr(run.economy, "counted", lambda *_a: {"peasants": 2, "open_jobs": 0})
    monkeypatch.setattr(p, "would_bring", lambda *_a: 0.0)
    monkeypatch.setattr(run.growth, "waiting", lambda *_a: {})
    means = p.means(
        {"tick": 3000}, {"gold": 30000, "goods": {}, "popularity": 10000, "tax_level": 3}
    )
    assert means["stands"] == (run.mason.stands(3000) if spread else 0.0)
    assert run.mason.stands(3000) > 0


def test_what_she_foretells_of_a_storm_goes_into_the_record():
    p, _said, *_ = seated()
    noted = []
    p.note = lambda kind, tick, **fields: noted.append((kind, tick, fields))
    press = a_storm()
    course = [
        (0, 2, 105000.0, 0.0, 0.0, 0.0, 0.0, 0.0),
        (16.0, 1, 0.0, 15000.4, 0.0, 0.0, 0.0, 0.0),
    ]
    p.foretells(900, [(1, press, [7, 8], course), (1, press, [7], None)])
    first, later = noted
    assert first[:2] == ("event", 900) and first[2]["name"] == "storm_foretold"
    assert first[2]["units"] == [7, 8] and first[2]["lord"] == 5
    assert first[2]["course"] == [[0, 2, 105000, 0, 0, 0, 0, 0], [16, 1, 0, 15000, 0, 0, 0, 0]]
    assert later[2]["name"] == "storm_looked" and later[2]["men"] == 1 and "course" not in later[2]
    assert (later[2]["chance"], later[2]["fall"], later[2]["ticks"]) == (0.8, 3.0, 700)


def test_she_keeps_one_peasant_for_the_workplace_she_would_build_until_there_is_none(monkeypatch):
    # match 20261230T215724Z: her post took everybody first, her builder saw nobody free and built nothing
    p, picture, s = after_a_raid(5000)
    monkeypatch.setattr(p, "next_wish", lambda *_told: (None, None, False))
    monkeypatch.setattr(p, "castle_wants", lambda *_told: 0)
    seen = {"tick": 9}
    for brings, free, keeps in ((5.0, 0, 1), (5.0, 3, 0), (0.0, 0, 0)):
        monkeypatch.setattr(p, "next_job", lambda *_told, brings=brings: brings)
        p.build_with(seen, picture, dict(s, peasants=s["open_jobs"] + free))
        assert p.builds_for == keeps, (brings, free)


@pytest.mark.parametrize("first, raised", [(False, 1), (True, 2)])
def test_while_work_brings_more_her_post_leaves_the_peasant_her_builder_has_a_workplace_for(
    monkeypatch, first, raised
):
    p, _said, _notes, bridge, world, _locked = seated()
    monkeypatch.setattr(p, "his_assassins", lambda picture: {})
    monkeypatch.setattr(p.council.strikes, "_long", lambda s, plan: False)
    monkeypatch.setattr(p.council.strikes, "first", lambda s: first)
    world.buildings, p.builds_for = his_houses(*HIS_CASTLE), 1
    more = {"gold": 1000, "buildings": dict(AFTER_OPENING), "workers": STAFF}
    p.step(scene(3, world, archers(ARCHERS_HOME), peasants=2, **more))
    assert len([c for c in bridge.sent if "werbe" in c]) == raised


@pytest.mark.skipif(os.name != "nt", reason="a lock of Windows")
def test_a_second_start_that_was_refused_does_not_hold_the_lock():
    """The window of a refused start stays open until somebody presses a key. The next start after the first one has ended has to work."""
    name = "samurai_test_lock_%d" % os.getpid()
    first = run.only_one(name)
    assert first and run.only_one(name) is None
    close = ctypes.WinDLL("kernel32").CloseHandle
    close.argtypes = [ctypes.c_void_p]
    close(first)
    again = run.only_one(name)
    assert again
    close(again)


@pytest.mark.parametrize(("screen", "plays"), [(14, True), (16, True), (20, False), (41, False)])
def test_she_plays_on_while_somebody_has_clicked_on_a_building(screen, plays):
    """Until 02.01.2027 she took the match for left as long as the menu of a building or of the reports was open."""
    p, _said = player(Bridge())
    p.step(view(100))
    assert p.last["tick"] == 100 and not p.outside
    p.step(view(150, screen=screen))
    assert (p.last["tick"] == 150, p.outside) == (plays, not plays)


@pytest.mark.parametrize("works", [True, False])
def test_as_a_storm_begins_the_match_is_saved_so_that_it_can_be_played_again(monkeypatch, works):
    p, said, notes, *_ = seated(saves=True)
    names = []
    monkeypatch.setattr(p.hands, "save", lambda name: names.append(name) or works)
    p.storms_out(
        169298, [(1, "begins", list(range(16)), a_storm()), (3, "begins", [20], a_storm())]
    )
    (name,) = names
    assert name.startswith("SAI ") and name.endswith(" P2 Sturm T169298") and len(name) <= 32
    (note,) = [event for event in notes.of("event") if "saved" in event["name"]]
    assert (note["name"], note["tick"]) == ("saved" if works else "not_saved", 169298)
    assert ("gesichert: „%s“" % name in said[0]) == works and len(said) == 3
    for how in ("lures", "breaks_off"):
        p.storms_out(900, [(1, how, [1, 2], a_storm(why="stuck"))])
    assert len(names) == 1, "only as one begins"


def test_a_bridge_that_cannot_save_is_not_asked():
    p, said, notes, bridge, *_ = seated()
    p.storms_out(900, [(1, "begins", list(range(16)), a_storm())])
    assert bridge.sent == [] and len(said) == 1
