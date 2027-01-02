"""SamurAI's hands (ai/hands/hands.py): reading the bridge's answers and building the commands, without the game.

The line formats are the bridge's own (logik.lua); the single lines are real answers from the probe matches of 22. and
23.12.2026 in the vanilla instance."""

import ast
import importlib.util
import itertools
import types
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
PATH = ROOT / "ai" / "hands" / "hands.py"
spec = importlib.util.spec_from_file_location("samurai_hands", PATH)
hands = importlib.util.module_from_spec(spec)
spec.loader.exec_module(hands)

SEARCH = (
    "[villagestudio]: PLATZSUCHE Mapper 51 Groesse 3 um (344,195): 8 frei von 102 geprueft: "
    "(339,200) (340,200) (341,200) (342,200) (343,190) (343,200) (344,190) (344,200)"
)
NOTHING = "[villagestudio]: PLATZSUCHE Mapper 72 Groesse 10 um (344,195): 0 frei von 961 geprueft: "
RECEIPT = "[villagestudio]: QUITTUNG 14383843849"
QUEUED = (
    "[villagestudio]: BAUE Tick 151: Mapper 51 bei (339,200), Groesse 3, Drehung 0 - abgesetzt=true"
)
HUT = {"mapper": 51, "b": 3}


def row(n):
    """A bridge that knows n free places in a row east of the centre and honours r and max, like logik.lua does."""

    questions = []

    def send(commands):
        p = commands[0]["platzsuche"]
        questions.append(p)
        assert len(questions) < 50, "she asks for ever"
        free = [(p["x"] + i, p["y"]) for i in range(1, n + 1) if i <= p["r"]][: p["max"]]
        head = "[villagestudio]: PLATZSUCHE Mapper %d Groesse %d um (%d,%d): " % (
            p["mapper"],
            p["groesse"],
            p["x"],
            p["y"],
        )
        return [
            head + "%d frei von 9 geprueft: " % len(free) + " ".join("(%d,%d)" % f for f in free),
            RECEIPT,
        ]

    return send


def test_the_centre_of_a_place_search_is_not_a_free_place():
    places = hands.free_places([SEARCH, RECEIPT])
    assert places[0] == (339, 200)
    assert (344, 195) not in places
    assert len(places) == 8
    assert hands.free_places([NOTHING]) == []


def test_buildings_are_read_with_number_owner_and_place():
    lines = [
        "[villagestudio]: GEBAEUDE 7: Typ 41, Spieler 2, Ort (340,196), Eingang (343,199)",
        "[villagestudio]: GEBAEUDE: 1 gefunden.",
    ]
    assert hands.buildings(lines) == [(7, 2, 340, 196)]
    assert hands.buildings(["[villagestudio]: GEBAEUDE: 0 gefunden."]) == []


def test_the_wood_cost_is_read_from_the_games_answer():
    line = "[villagestudio]: KOSTEN Typ 3: Holz 3->3, Stein 0->0, Eisen 0->0, Pech 0->0, Gold 0->0"
    assert hands.wood_cost([line]) == 3
    assert hands.wood_cost([RECEIPT]) is None


TREE_HEAD = "nr art zustand x y stufe rest voll groesse\n"  # the head of abzug/baeume.txt (team probe 7, 24.12.2026)


def test_trees_are_read_from_the_bridges_list():
    text = (
        TREE_HEAD + "3 2 2 33 230 3 9 9 3\n6 2 2 39 236 3 9 9 3\n"
    )  # two rows as the list of team probe 7 has them
    assert hands.trees(text) == [(33, 230), (39, 236)]
    assert hands.nearest(hands.trees(text), (40, 240)) == (39, 236)
    assert hands.nearest([], (40, 240)) is None
    assert hands.distance((134, 135), (344, 195)) == 210


def test_only_trees_a_woodcutter_fells_are_read():
    # the list also holds bushes and the trees of apple farms: on Green Haven 227 of 1292 rows were fellable (team
    # probe 7). A woodcutter takes state 2, a stage below 4 and wood left (docs/research/Spielwissen.md)
    rows = [
        "1 19 4 92 261 4 0 0 0",  # a bush (the first row of that list)
        "2 15 2 371 200 3 0 0 1",  # a tree of an apple farm: no wood in it
        "3 2 2 186 197 3 9 9 3",  # a grown tree
        "4 2 2 10 10 4 9 9 3",  # stage 4: passed over
        "5 1 2 20 20 1 2 9 1",  # a young tree with wood
        "6 2 3 30 30 3 9 9 3",  # another state
        "7 2 2 40 40 3 0 9 3",  # felled empty: no wood left in it
    ]
    assert hands.trees(TREE_HEAD + "\n".join(rows) + "\n") == [(186, 197), (20, 20)]
    assert hands.logs(TREE_HEAD + "\n".join(rows) + "\n") == {(186, 197): 9, (20, 20): 2}


def test_a_tree_list_without_the_columns_she_needs_names_no_tree():
    assert hands.trees("nr art x y\n1 2 5 5\n") == []
    assert hands.trees("") == []


AI_TYPE_OF_2 = 0x011654E0  # source: the address the bridge named when the AI type of place 2 was written (team probe 3, 24.12.2026: "POKE 0x011654E0: 17 -> 0")


def poked(commands):
    """The bridge's answer to writes: one line each."""
    return ["[villagestudio]: POKE 0x%08X: 9 -> %d" % (c["poke"], c["wert"]) for c in commands]


def test_taking_over_is_two_writes_in_one_list_the_entry_first_and_needs_both_answers():
    # measured 24.12.2026 (team probe 3): with the entry alone the game still set the place's tax and called its units
    # back; with the AI type at 0 as well it left both to her. The computer player stays named: it keeps the place in
    # the match after a load.
    assert hands.take_over_commands(2) == [
        {"poke": 0x0191DE18, "wert": 1},
        {"poke": AI_TYPE_OF_2, "wert": 0},
    ]
    sent = []

    def answers(commands):
        sent.append(commands)
        return poked(commands) + [RECEIPT]

    hands.Hands(answers, 2).take_over()
    assert [[c["poke"] for c in commands] for commands in sent] == [[0x0191DE18, AI_TYPE_OF_2]]
    with pytest.raises(hands.NoAnswer):
        hands.Hands(lambda commands: [RECEIPT], 2).take_over()
    with pytest.raises(hands.NoAnswer):  # one of the two writes without its answer is no take-over
        hands.Hands(lambda commands: poked(commands[:1]), 2).take_over()


def test_giving_a_place_back_writes_the_ai_type_one_above_its_computer_player_then_the_entry_gone():
    # for a game she finds she cannot play in: the place has its built-in computer player again (team probe 3, step 8)
    assert hands.give_back_commands(2, 16) == [
        {"poke": AI_TYPE_OF_2, "wert": 17},
        {"poke": 0x0191DE18, "wert": -1},
    ]
    assert hands.give_back_commands(2, 1)[0] == {"poke": AI_TYPE_OF_2, "wert": 2}
    sent = []

    def answers(commands):
        sent.extend(commands)
        return poked(commands)

    hands.Hands(answers, 2).give_back(16)
    assert [(c["poke"], c["wert"]) for c in sent] == [(AI_TYPE_OF_2, 17), (0x0191DE18, -1)]
    with pytest.raises(hands.NoAnswer):
        hands.Hands(lambda commands: [RECEIPT], 2).give_back(16)


def place(entry, computer, kind):
    return {"human_entry": entry, "current_ai": computer, "ai_type": kind}


@pytest.mark.parametrize(
    "fields, reads",
    [
        ((1, 0, 0), "human"),  # measured 24.12.2026: the human's place
        ((-1, 1, 2), "computer"),  # the Rat's place
        ((1, 1, 2), "half"),  # the Rat's place with the entry written
        ((1, 1, 0), "held"),  # and with its AI type at 0 as well: hers
        ((-1, 16, 17), "computer"),
        ((1, 16, 17), "half"),
        ((1, 16, 0), "held"),  # measured 24.12.2026, team probe 3, step 6
        (
            (-1, 16, 0),
            "orphan",
        ),  # the same place after a load with nobody keeping the seat (step 7)
        ((-1, 0, 0), None),  # her older three-write take-over after a load: nobody for the game
        ((0, 0, 0), None),
        ((7, 1, 2), None),  # another entry: a player of a network game
        ((7, 16, 0), None),
        ((-1, 16, 16), None),  # the fields do not agree
        ((1, 0, 17), None),
        ((-1, 17, 18), None),  # no such computer player
        ((-1, 200, 201), None),
    ],
)
def test_a_place_reads_as_a_computer_players_only_when_its_three_fields_agree(fields, reads):
    assert hands.seat(place(*fields)) == reads


def test_a_view_of_an_older_eye_without_these_fields_names_no_seat():
    assert hands.seat({"slot": 2, "ai_type": 17}) is None


BRIDGE = "\n".join("  if cmd.%s ~= nil then" % word for word in hands.COMMANDS)


def test_a_bridge_that_knows_every_command_of_her_hands_lacks_none():
    assert hands.unknown_commands(BRIDGE) == []


@pytest.mark.parametrize("word", hands.COMMANDS)
def test_a_command_the_bridge_does_not_know_is_named(word):
    bridge = BRIDGE.replace("cmd.%s ~= nil" % word, "cmd.other ~= nil")
    assert hands.unknown_commands(bridge) == [word]


def test_whether_a_bridge_can_have_a_moat_filled_in_is_read_from_its_text():
    """Without it she plays as well: it is no command her hands cannot do without."""
    branch = '    elseif type(a.zuschuetten) == "table" then'
    assert hands.fills_moats(BRIDGE + branch) and not hands.fills_moats(BRIDGE)
    assert not hands.fills_moats("-- zuschuetten") and not hands.unknown_commands(BRIDGE)


def test_she_writes_nothing_into_the_game_but_whose_place_it_is():
    """docs/FAIRNESS.md, R2: no value of the game is changed in a match. On 27.12.2026 her quick hand was about to put back the pictures of
    her own men who waited; it had not played yet. What she may do is what a human player can do: orders."""
    writes = set()
    for path in sorted((ROOT / "ai").rglob("*.py")):
        tree = ast.parse(path.read_text(encoding="utf-8"))
        for function in ast.walk(tree):
            if isinstance(function, (ast.FunctionDef, ast.AsyncFunctionDef)):
                keys = [k for n in ast.walk(function) if isinstance(n, ast.Dict) for k in n.keys]
                if any(isinstance(key, ast.Constant) and key.value == "poke" for key in keys):
                    writes.add((path.name, function.name))
    assert writes == {("hands.py", "take_over_commands"), ("hands.py", "give_back_commands")}


def test_a_word_that_only_stands_in_a_comment_of_the_bridge_is_not_known():
    assert hands.unknown_commands(
        "-- baue, poke, gebaeude, kosten, rohstoffkarte, platzsuche"
    ) == list(hands.COMMANDS)


def test_every_command_her_hands_send_stands_in_the_list_her_starter_checks():
    # the list is what she looks for in a game's bridge: a command sent but not listed would go unchecked
    sent = []

    def send(commands):
        # the sender of a command, the value of a poke, and for whom and from where the look at everything reckons
        # belong to a command; they are no command words
        # belong to a command, and so does the number of words of a look into the game's memory
        beside = ("player", "wert", "fuer", "von", "worte")
        sent.extend(word for command in commands for word in command if word not in beside)
        return [
            "POKE 0x0191DE18 POKE 0x011654E0 GEBAEUDE: KOSTEN Typ 3: Holz 3->3 PLATZSUCHE geprueft: (1,1) BAUE "
            "abgesetzt=true ROHSTOFFKARTE LAGEBILD WERBE SPIELBEFEHL WEGTEST 7: 1 PEEK WEGKARTE ANGRIFF eingereiht "
            "Tick 9: 1 Einheiten, Schlange 1 PLATZKARTE ABREISSEN HALTEN Tick 9: 1 Einheiten festgehalten bei (5,5) AUFLOESEN"
        ] + ["PEEK 0x%08X: 00000000" % c["peek"] for c in commands if c.get("worte") == 1]

    h = hands.Hands(send, 2)
    h.take_over()
    h.cost(3)
    h.where(3)
    h.places(HUT, (1, 1), 15, 1)
    h.build(HUT, (1, 1))
    h.tree_list(lambda name: "")
    h.everything(lambda name: "", (1, 1))
    h.recruit(70, 1)
    h.set_level(hands.TAX, 3)
    h.order([([7], "walk", (5, 5)), ([7], "run", (5, 5))])
    h.prices()
    h.walls(lambda name: "tick 1 x0=1 y0=1 x1=1 y1=1\n0:0:0:0:8:0\n", (1, 1), (1, 1))
    h.free_ground(lambda name: "mapper=51 groesse=3 x0=1 y0=1 x1=1 y1=1\n+\n", HUT, 3, (1, 1), 0)
    h.tear_down(80)
    slave = {hands.WHO: 1, hands.OWNER: 2, hands.KIND: 71, hands.DYING: 0}
    h.look = lambda units, _fields: (9, dict.fromkeys(units, slave))
    h.disband([7], 71)
    assert set(sent) == set(hands.COMMANDS)


def test_the_map_of_free_places_is_asked_for_a_square_inside_the_map_and_read_with_its_first_tile():
    sent = []

    def send(commands):
        sent.extend(commands)
        return ["PLATZKARTE Mapper 51 Groesse 5 (0,199)-(22,221): 3 frei"]

    text = "mapper=51 groesse=5 x0=0 y0=199 x1=22 y1=221\n+3+\n00+\n"
    low, rows = hands.Hands(send, 2).free_ground(lambda name: text, HUT, 5, (11, 210), 11)
    assert sent == [
        {
            "platzkarte": {
                "spieler": 2,
                "mapper": HUT["mapper"],
                "groesse": 5,
                "x0": 0,
                "y0": 199,
                "x1": 22,
                "y1": 221,
            }
        }
    ]
    assert low == (0, 199) and rows == ["+3+", "00+"]
    # at the edge of the map the square ends with it
    square = hands.Hands(send, 2).square((3, 395), 11)
    assert square == {"x0": 0, "y0": 384, "x1": 14, "y1": hands.MAP_TILES - 1}


def test_the_ground_of_every_tile_is_read_from_the_map_of_ways():
    text = "tick 7 x0=10 y0=199 x1=11 y1=200\nff:0:3:0:8:0 ff:0:0:80:8:0\nf:12:3:10000:9:52 1:0:14:0:8:0\n"
    h = hands.Hands(lambda commands: ["WEGKARTE Tick 7"], 2)
    assert h.areas(lambda name: text, (10, 199), 1) == ((10, 199), [[3, 0], [3, 14]])


@pytest.mark.parametrize(
    "y, first, last",
    [(0, 199, 200), (100, 99, 300), (199, 0, 399), (200, 0, 399), (300, 100, 299), (399, 199, 200)],
)
def test_the_map_is_a_diamond(y, first, last):
    """The game's own table of rows, read on 13.11.2026 (data/research/kartenraute_400.json)."""
    assert [x for x in range(-2, 402) if hands.on_the_map(x, y)] == list(range(first, last + 1))
    assert not hands.on_the_map(199, -1) and not hands.on_the_map(199, 400)


def test_what_the_bridges_maps_show_beside_the_map_is_not_there():
    """Row 300 of the map begins at x = 100: what the bridge writes for 98 and 99 are tiles of other rows."""
    ore = "x0=98 y0=300 x1=101 y1=301\nbbbb\niiii\n"
    assert hands.deposits(ore) == {"stone": [(100, 300), (101, 300)], "iron": [(101, 301)]}
    ground = "mapper=51 groesse=3 x0=98 y0=300 x1=101 y1=300\n++++\n"
    assert hands.place_rows(ground) == ((98, 300), ["00++"])
    ways = (
        "tick 7 x0=98 y0=300 x1=101 y1=300\nff:0:3:0:8:0 ff:0:3:0:8:0 ff:0:3:0:8:0 ff:0:4:0:8:0\n"
    )
    assert hands.area_rows(ways) == ((98, 300), [[0, 0, 3, 4]])


def test_a_place_beside_the_map_is_passed_over():
    free = [(99, 300), (98, 301), (103, 300)]

    def answers(commands):
        most = commands[0]["platzsuche"]["max"]
        named = " ".join("(%d,%d)" % place for place in free[:most])
        return ["PLATZSUCHE Mapper 51 Groesse 3 um (101,300): 3 frei von 9 geprueft: %s" % named]

    assert hands.Hands(answers, 2).place(HUT, (101, 300)) == (103, 300)


def test_a_building_is_torn_down_by_its_number_and_a_refusal_is_told():
    sent, answers = [], ["ABREISSEN Tick 9: Nr 80 (Typ 10, uid 9) - abgesetzt=true"]
    h = hands.Hands(lambda commands: sent.extend(commands) or answers, 2)
    assert h.tear_down(80) is True
    assert sent == [{"player": 2, "abreissen": {"nr": 80}}]
    answers[:] = ["ABREISSEN Nr 80 abgelehnt: gehoert Spieler 1"]
    assert h.tear_down(80) is False
    answers[:] = [
        "ABSENDER: Eintrag 5 passt nicht - Befehl 28 nicht gestempelt",
        "ABREISSEN - abgesetzt=true",
    ]
    with pytest.raises(hands.NotStamped):
        h.tear_down(80)
    answers[:] = ["[villagestudio]: QUITTUNG 1"]
    with pytest.raises(hands.NoAnswer):
        h.tear_down(80)


COST_LINE = "KOSTEN Typ %d: Holz %d->%d, Stein %d->%d, Eisen 0->0, Pech 0->0, Gold %d->%d"  # source: logik.lua kostenBefehl


def test_everything_buildings_cost_is_read_from_the_games_own_table_in_one_go():
    sent = []

    def answers(commands):
        sent.append(commands)
        # a fletcher's workshop and a woodcutter's hut in vanilla; type 99 is a number the game names no cost for
        return lines(COST_LINE % (12, 20, 20, 0, 0, 100, 100), COST_LINE % (3, 3, 3, 0, 0, 0, 0))

    assert hands.Hands(answers, 2).costs([12, 3, 99]) == {
        12: {"wood": 20, "stone": 0, "iron": 0, "pitch": 0, "gold": 100},
        3: {"wood": 3, "stone": 0, "iron": 0, "pitch": 0, "gold": 0},
    }
    # one list with a question for each: until 25.12.2026 a list for each, and a second gone at her start
    assert sent == [[{"kosten": {"typ": 12}}, {"kosten": {"typ": 3}}, {"kosten": {"typ": 99}}]]
    assert (
        hands.full_cost(lines("KOSTEN Typ 3: Holz 3->3")) is None
    )  # a bridge that names the wood only
    with pytest.raises(hands.NoAnswer):
        hands.Hands(lambda commands: lines("QUITTUNG 1"), 2).costs([12])


def test_the_markets_sale_prices_are_read_from_the_game_by_the_number_of_the_ware():
    # the table of the base game as shc-lexicon goods.json has it: a lot of wood (ware 2) sells for 5, of stone (4)
    # for 35, of iron (6) for 115, of fruit (13) for 20
    words = [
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
    sent = []

    def answers(commands):
        sent.extend(commands)
        return lines(
            "PEEK 0x%08X: %s" % (hands.SALE_PRICES, " ".join("%08X" % word for word in words))
        )

    prices = hands.Hands(answers, 2).prices()
    assert sent == [{"peek": hands.SALE_PRICES, "worte": hands.WARE_COUNT}]
    assert (prices[2], prices[4], prices[6], prices[13], prices[17]) == (5, 35, 115, 20, 75)
    assert 0 not in prices and 15 not in prices  # what sells for nothing is no ware of the market
    assert hands.sale_prices(lines("PEEK 0x00000010: 00000005")) == {}  # another place in memory


def test_stone_and_iron_ore_are_found_in_the_bridges_resource_map():
    # logik.lua rohstoffkarte: a head line with the rectangle, then a row for every y; b stone, i iron, B a building
    text = "x0=100 y0=200 x1=104 y1=202\n..b.G\n.bbB.\ni...w\n"
    sent = []

    def answers(commands):
        sent.extend(commands)
        return lines("ROHSTOFFKARTE (95,195)-(105,205): b=3 i=1 -> abzug/rohstoffe.txt, baeume.txt")

    found = hands.Hands(answers, 2).resources(lambda name: text, (100, 200), 5)
    assert found == {"stone": [(102, 200), (101, 201), (102, 201)], "iron": [(100, 202)]}
    assert sent == [{"rohstoffkarte": {"x0": 95, "y0": 195, "x1": 105, "y1": 205}}]
    assert hands.deposits("") == {"stone": [], "iron": []}
    # at the edge of the map the rectangle ends with the map
    hands.Hands(answers, 2).resources(lambda name: text, (3, 398), 10)
    assert sent[-1] == {"rohstoffkarte": {"x0": 0, "y0": 388, "x1": 13, "y1": 399}}


def lines(*texts):
    return ["[villagestudio]: " + text for text in texts]


RECRUITED = "WERBE Tick 340: Typ 70 in Gebaeude 0 - abgesetzt=%s"  # source: logik.lua "werbe"; read in team probe 3


def test_recruits_go_out_one_command_each_with_her_place_and_the_taken_ones_are_counted():
    sent = []

    def answers(commands):
        sent.extend(commands)
        return lines(RECRUITED % "true", RECRUITED % "false", RECRUITED % "true")

    assert hands.Hands(answers, 2).recruit(70, 3) == 2
    assert [(c["player"], c["werbe"]) for c in sent] == [(2, {"typ": 70, "gebaeude": 0})] * 3
    assert len({id(c) for c in sent}) == 3  # the channel gives every command its own number
    with pytest.raises(hands.NoAnswer):
        hands.Hands(lambda commands: [RECEIPT], 2).recruit(70, 1)


TAXED = "SPIELBEFEHL Tick 596: Nr 34 Werte [8] - abgesetzt=%s"  # source: team probe 3, step 3


def test_the_tax_goes_out_as_the_games_command_34_with_her_place():
    sent = []

    def answers(commands):
        sent.extend(commands)
        return lines(TAXED % "true")

    assert hands.Hands(answers, 2).set_level(hands.TAX, 8) is True
    assert [(c["player"], c["spielbefehl"]) for c in sent] == [(2, {"nr": 34, "werte": [8]})]
    assert hands.Hands(lambda commands: lines(TAXED % "false"), 2).set_level(hands.TAX, 8) is False
    with pytest.raises(hands.NoAnswer):
        hands.Hands(lambda commands: [RECEIPT], 2).set_level(hands.TAX, 8)


UNSTAMPED = "ABSENDER: Eintrag 5 passt nicht (Art 31, Zustand 0) - Befehl 31 nicht gestempelt"


@pytest.mark.parametrize(
    "act, answer",
    [
        (lambda h: h.recruit(70, 1), RECRUITED % "true"),
        (lambda h: h.set_level(hands.TAX, 8), TAXED % "true"),
        (
            lambda h: h.order([([7], "unit", 9)]),
            "ANGRIFF eingereiht Tick 9: 1 Einheiten, Schlange 1",
        ),
    ],
)
def test_a_command_that_went_in_without_her_stamp_stops_her_whatever_it_was(act, answer):
    # without her place as its sender it acts for the human: it would spend his gold or move his units
    with pytest.raises(hands.NotStamped):
        act(hands.Hands(lambda commands: lines(UNSTAMPED, answer), 2))


def test_the_tiles_around_a_tile_come_nearest_first_and_stay_on_the_map():
    around = hands.rings((5, 5), 1)
    assert around[0] == (5, 5) and len(around) == 9
    assert set(around[1:5]) == {
        (4, 5),
        (6, 5),
        (5, 4),
        (5, 6),
    }  # the four that touch it before the corners
    assert len(hands.rings((5, 5), 2)) == 25
    corner = hands.rings((0, 0), 1)
    assert sorted(corner) == [(0, 0), (0, 1), (1, 0), (1, 1)]
    edge = hands.rings((hands.MAP_TILES - 1, 7), 1)
    assert all(x < hands.MAP_TILES for x, y in edge) and len(edge) == 6


def test_the_way_test_is_read_for_the_unit_asked_about():
    answer = lines("WEGTEST 30: 1011 (Typ 37, altes Laufziel (137,275) zurueck)")
    assert hands.way_bits(answer, 30) == "1011"
    assert hands.way_bits(answer, 31) is None
    assert hands.way_bits(lines("WEGTEST 30: keine eigene Einheit"), 30) is None


def way_test(refused, sent, lists=None, men=None, step=2):
    """Stands in for the bridge's way test and its queue: takes every tile but the `refused` ones. `sent` gets every
    command, `lists` the words of the commands of every list but the ones that only look. `men`: {unit: {field: number}}, what stands
    in the game's list of units; who is not named is there and has nothing to do. Whoever is told to stop has no target any more, and
    he has ended his step after `step` more looks."""
    men, tick, ends = {} if men is None else men, itertools.count(1000), {}

    def there(address):
        if address == hands.GAME_TICK:
            return next(tick)
        nr, field = divmod(address - hands.UNITS, hands.UNIT_SIZE)
        return men.get(nr, {}).get(field, int(field == hands.WHO))

    def answers(commands):
        looks = all("peek" in c for c in commands)
        if looks:
            for nr in list(ends):
                ends[nr] -= 1
                if ends[nr] <= 0:
                    men[nr][hands.WALKS] = 0
            return lines(*("PEEK 0x%08X: %08X" % (c["peek"], there(c["peek"])) for c in commands))
        sent.extend(commands)
        if lists is not None:
            lists.append([word for c in commands for word in c if word != "player"])
        out, place = [], 0
        for c in commands:
            if "wegtest" in c:
                bits = "".join("0" if tuple(p) in refused else "1" for p in c["wegtest"]["punkte"])
                out.append(
                    "WEGTEST %d: %s (Typ 37, altes Laufziel (1,1) zurueck)"
                    % (c["wegtest"]["nr"], bits)
                )
            if "laufDirekt" in c:
                out.append("LAUFDIREKT: true")
            if "nr" in c.get("halten", {}):
                n, x, y = len(c["halten"]["nr"]), c["halten"]["x"], c["halten"]["y"]
                out.append("HALTEN Tick 9: %d Einheiten festgehalten bei (%d,%d)" % (n, x, y))
            if c.get("angriff", {}).get("halt"):
                for nr in c["angriff"]["einheiten"]:
                    men.setdefault(nr, {})[hands.SENT_AT] = 3
                    ends[nr] = step
            if "angriff" in c:
                place += 1
                out.append(
                    "ANGRIFF eingereiht Tick 9: %d Einheiten, Schlange %d"
                    % (len(c["angriff"]["einheiten"]), place)
                )
        return lines(*out)

    return answers


FIRE = {
    (134, 278),
    (133, 279),
    (134, 279),
    (135, 279),
    (134, 280),
}  # source: the camp fire in front of her keep, team probe 3 (way test, 24.12.2026)


def test_a_walk_goes_to_the_nearest_tile_the_game_takes_the_direct_way_with_her_place():
    sent = []
    h = hands.Hands(way_test(FIRE, sent), 2)
    # a tile the game takes: straight there
    assert h.order([([30, 31], "walk", (140, 284))]) == [hands.Told("queued", (140, 284), 1)]
    walk = [c for c in sent if "angriff" in c][-1]
    assert walk == {"player": 2, "angriff": {"einheiten": [30, 31], "lauf": [140, 284]}}
    assert sent[sent.index(walk) - 1] == {"laufDirekt": True}  # in the same list, right before
    # the middle of the camp fire: the nearest tile beside it
    [told] = h.order([([30, 31], "walk", (134, 279))])
    assert told.spot not in FIRE and hands.distance(told.spot, (134, 279)) == 1
    assert [c for c in sent if "angriff" in c][-1]["angriff"]["lauf"] == list(told.spot)
    assert all(c["wegtest"]["nr"] == 30 and c["player"] == 2 for c in sent if "wegtest" in c)


HALT = {"player": 2, "angriff": {"einheiten": [30], "halt": True}}


def test_who_still_has_a_unit_as_his_target_stops_before_he_walks():
    # his group keeps it: as soon as it walks somewhere else the game sends all of them at it again
    sent, asked = [], []
    men = {
        30: {hands.SENT_AT: hands.AT_A_UNIT, hands.WALKS: 2, hands.STATE: 101},
        31: {hands.SENT_AT: 9, hands.WALKS: 2, hands.STATE: 101},  # sent at a house: that stays
    }
    h = hands.Hands(way_test(set(), sent, asked, men), 2)
    assert h.order([([30, 31], "walk", (140, 284))]) == [hands.Told("queued", (140, 284), 1)]
    assert asked == [["wegtest"], ["angriff"], ["laufDirekt", "angriff"]]
    assert sent[1] == HALT and sent[-1]["angriff"]["einheiten"] == [30, 31]
    assert men[30][hands.WALKS] == 0  # and the way goes out only when he stands
    # from now on he walks without that
    h.order([([30, 31], "walk", (140, 280))])
    assert asked[3:] == [["wegtest"], ["laufDirekt", "angriff"]]


def test_who_walks_stops_before_he_storms_and_all_of_them_hear_it_together():
    sent, asked, many = [], [], list(range(30, 37))
    men = {30: {hands.WALKS: 2, hands.STATE: 101}}
    h = hands.Hands(way_test(set(), sent, asked, men), 2)
    assert h.order([(many, "storm", 116)]) == [hands.Told("queued", None, 2)]
    assert asked == [["angriff"], ["angriff", "angriff"]]
    assert sent[0] == HALT and [c["angriff"]["ziel"] for c in sent[1:]] == [116, 116]
    assert [c["angriff"]["einheiten"] for c in sent[1:]] == [many[:5], many[5:]]
    # when all of them stand nobody is told to stop, and somebody else in the field walks on
    men[50] = {hands.WALKS: 2, hands.STATE: 101}
    h.order([(many, "storm", 116), ([50], "unit", 9), ([51], "building", 45)])
    assert asked[2:] == [["angriff"] * 4]


def test_an_order_nobody_has_to_stop_for_does_not_wait_for_the_others():
    """Two men at her keep were to strike somebody there and heard it 20 ticks later, because six others were stopped first
    (repro9_everybody_waits.py in belege/2026-12-27_klicken/pruefer14)."""
    sent, many, to = [], list(range(30, 37)), (140, 284)
    men = {36: {hands.WALKS: 2, hands.STATE: 101}}
    h = hands.Hands(way_test(set(), sent, None, men), 2)
    orders = [(many, "storm", 116), ([51, 52], "unit", 9), ([53], "run", to), ([54], "walk", to)]
    assert [told[0] for told in h.order(orders)] == ["queued"] * 4 and h.stopped[0] == [36]
    went = [c.get("halten") or c.get("angriff") for c in sent]
    went = [(c.get("nr") or c["einheiten"], c.get("halt", False)) for c in went if c]
    assert went == [
        ([53], False),
        ([51, 52], False),
        ([54], False),
        ([36], True),
        # he belongs to the second part of his order: the first one waits with him, for they set off together
        (many[:5], False),
        (many[5:], False),
    ]


def test_whom_she_stopped_is_said_for_the_order_it_was_and_not_for_the_next_one():
    # her starter notes it down after every order (run.py)
    men = {30: {hands.WALKS: 2, hands.STATE: 101}}
    nowhere = set(hands.rings((50, 50), hands.WIDE))
    h = hands.Hands(way_test(nowhere, [], None, men), 2)
    h.order([([30], "storm", 116)])
    units, ticks = h.stopped
    assert units == [30] and ticks == 1, "at the second look he stands"
    # there is no way to this tile: nobody hears anything
    assert h.order([([30], "walk", (50, 50))]) == [hands.Told("no_way")] and h.stopped is None
    h.order([([30], "storm", 116)])
    assert h.stopped is None, "he stands already"


@pytest.mark.parametrize("state", [hands.RALLIES, *hands.HANGS])
def test_neither_a_recruit_nor_who_hangs_on_a_wall_is_told_to_stop(state):
    # the first would go home, the other hears nothing
    sent = []
    men = {30: {hands.SENT_AT: hands.AT_A_UNIT, hands.WALKS: 2, hands.STATE: state}}
    h = hands.Hands(way_test(set(), sent, None, men), 2)
    h.order([([30], "walk", (140, 284)), ([30], "storm", 116)])
    assert not any("halt" in c.get("angriff", {}) for c in sent)


@pytest.mark.parametrize(
    ("man", "looks"),
    [
        ({hands.STATE: hands.FIGHTS}, 1),  # at blows with somebody: he goes on with it
        ({hands.STATE: hands.HANGS[0]}, 1),
        ({hands.WHO: 0}, 1),  # gone
        ({hands.DYING: 1}, 1),
        (
            {},
            hands.LONGEST_STEP + 1,
        ),  # he walks on: by then nobody is in the step in which he heard it
    ],
)
def test_she_waits_until_everybody_stands_but_not_for_who_never_will(man, looks):
    men = {30: {hands.WALKS: 2} | man, 31: {}}
    answers, asked = way_test(set(), [], None, men, step=1000), []
    h = hands.Hands(lambda commands: asked.append(commands) or answers(commands), 2)
    h.halt([30, 31])
    assert len(asked) == 1 + looks


def test_she_does_not_wait_for_ever_while_the_match_is_held():
    # nobody hears the stop then: he keeps his target
    asked, men = [], {30: {hands.SENT_AT: hands.AT_A_UNIT}}
    answers = way_test(set(), [], None, men)

    def held(commands):
        asked.append(commands)
        said = answers(commands)
        men[30][hands.SENT_AT] = hands.AT_A_UNIT
        return said

    hands.Hands(held, 2).halt([30])
    assert len(asked) == 1 + hands.QUESTIONS


def test_she_waits_until_the_last_of_them_has_heard_it():
    # the bridge hands its orders out one after the other: until then one of the two still has his target
    asked, men = [], {30: {hands.SENT_AT: hands.AT_A_UNIT}, 31: {}}
    answers = way_test(set(), [], None, men)

    def slow(commands):
        asked.append(commands)
        said = answers(commands)
        men[30][hands.SENT_AT] = hands.AT_A_UNIT if len(asked) < 4 else 3
        return said

    hands.Hands(slow, 2).halt([30, 31])
    assert len(asked) == 5


def test_a_look_at_two_of_which_the_bridge_tells_one_is_no_answer():
    tick = "PEEK 0x%08X: 0000000A" % hands.GAME_TICK
    with pytest.raises(hands.NoAnswer):
        hands.Hands(lambda commands: lines(tick), 2).look([30], (hands.STATE,))


def test_a_stop_or_a_look_the_bridge_does_not_answer_is_no_answer():
    with pytest.raises(hands.NoAnswer):
        hands.Hands(lambda commands: [RECEIPT], 2).halt([30])
    with pytest.raises(hands.NoAnswer):
        hands.Hands(lambda commands: [RECEIPT], 2).look([30], (hands.STATE,))


def test_men_who_run_are_kept_at_the_tile_and_are_no_part_of_the_queue():
    # read in the bridge ("halten"): it leads them there again whenever the game leads them away, and leaves them what they are
    sent, asked = [], []
    h = hands.Hands(way_test(FIRE, sent, asked), 2)
    told = h.order([([30, 31], "run", (134, 279)), ([32], "unit", 116), ([33], "run", (140, 284))])
    spot = told[0].spot
    assert spot not in FIRE and hands.distance(spot, (134, 279)) == 1
    assert told == [
        hands.Told("queued", spot),
        hands.Told("queued", None, 1),
        hands.Told("queued", (140, 284)),
    ]
    assert asked == [["wegtest", "wegtest"], ["halten", "halten", "angriff"]]
    assert [c["halten"] for c in sent if "halten" in c] == [
        {"nr": [30, 31], "x": spot[0], "y": spot[1]},
        {"nr": [33], "x": 140, "y": 284},
    ]
    # an order to run alone is one, too
    assert h.order([([33], "run", (140, 284))]) == [hands.Told("queued", (140, 284))]


def test_a_tile_nobody_is_kept_at_is_no_answer():
    answers = way_test(set(), [])
    quiet = lambda commands: [line for line in answers(commands) if "HALTEN" not in line]  # noqa: E731
    with pytest.raises(hands.NoAnswer):
        hands.Hands(quiet, 2).order([([30], "run", (140, 284))])


def test_whom_she_lets_go_the_bridge_keeps_nowhere():
    sent = []
    h = hands.Hands(lambda commands: sent.extend(commands) or lines("HALTEN: 2 losgelassen"), 2)
    h.let_go({31: "x", 30: "y"})
    assert sent == [{"halten": {"los": [30, 31]}}]
    h.let_go({})
    assert len(sent) == 1


def test_where_the_game_takes_no_tile_near_there_nothing_is_sent():
    sent, asked = [], []
    everything = set(hands.rings((50, 50), hands.WIDE))
    told = hands.Hands(way_test(everything, sent, asked), 2).order([([30], "walk", (50, 50))])
    assert told == [hands.Told("no_way")] and asked == [["wegtest"]] * 2, "and nothing else asked"
    assert [c for c in sent if "angriff" in c or "laufDirekt" in c] == []
    asked = [len(c["wegtest"]["punkte"]) for c in sent]
    assert asked == [
        (2 * hands.NEAR + 1) ** 2,
        (2 * hands.WIDE + 1) ** 2,
    ]  # close by first, then wide


def test_a_tile_just_beyond_the_first_rings_is_found_by_the_wide_test():
    sent = []
    close = set(hands.rings((50, 50), hands.NEAR))
    [told] = hands.Hands(way_test(close, sent), 2).order([([30], "walk", (50, 50))])
    assert hands.distance(told.spot, (50, 50)) == hands.NEAR + 1


def test_a_way_test_for_a_unit_that_is_not_hers_finds_no_tile_and_one_without_an_answer_is_no_answer():
    refuses = lambda commands: lines("WEGTEST 30: keine eigene Einheit")  # noqa: E731
    walk = [([30], "walk", (5, 5))]
    assert hands.Hands(refuses, 2).order(walk) == [hands.Told("no_way")]
    with pytest.raises(hands.NoAnswer):
        hands.Hands(lambda commands: [RECEIPT], 2).order(walk)


def test_all_her_orders_of_a_picture_go_out_in_one_list_in_their_order():
    # one by one each waited for the answer to the one before it: of six the last came 20 to 33 ticks after the first
    # (belege/2026-12-26_raubzug/befehle_warten.txt)
    sent, asked = [], []
    h = hands.Hands(way_test(FIRE, sent, asked), 2)
    told = h.order(
        [
            ([30], "walk", (140, 284)),
            ([31, 32], "unit", 116),
            ([33], "walk", (134, 279)),
            ([34], "building", 45),
        ]
    )
    # every walk's way test in one question, then every order behind one switch to the direct way
    assert asked == [["wegtest", "wegtest"], ["laufDirekt"] + ["angriff"] * 4]
    assert [c["wegtest"]["nr"] for c in sent if "wegtest" in c] == [30, 33]
    assert [c["angriff"] for c in sent if "angriff" in c] == [
        {"einheiten": [30], "lauf": [140, 284]},
        {"einheiten": [31, 32], "ziel": 116},
        {"einheiten": [33], "lauf": list(told[2].spot)},
        {"einheiten": [34], "gebaeude": 45},
    ]
    assert [(one.answer, one.place) for one in told] == [
        ("queued", 1),
        ("queued", 2),
        ("queued", 3),
        ("queued", 4),
    ]


def test_only_the_walks_that_found_no_tile_close_by_are_asked_for_wide_and_one_without_a_way_holds_up_no_other():
    sent, asked = [], []
    beyond, nowhere = (50, 50), (200, 200)
    shut = set(hands.rings(beyond, hands.NEAR)) | set(hands.rings(nowhere, hands.WIDE))
    h = hands.Hands(way_test(shut, sent, asked), 2)
    told = h.order([([30], "walk", nowhere), ([31], "walk", (140, 284)), ([32], "walk", beyond)])
    assert asked == [["wegtest"] * 3, ["wegtest"] * 2, ["laufDirekt", "angriff", "angriff"]]
    assert [one.answer for one in told] == ["no_way", "queued", "queued"]
    assert told[1].spot == (140, 284)
    assert hands.distance(told[2].spot, beyond) == hands.NEAR + 1
    assert [one.place for one in told] == [0, 1, 2]


def test_orders_without_a_walk_ask_for_no_way():
    sent, asked = [], []
    hands.Hands(way_test(set(), sent, asked), 2).order([([34], "building", 45), ([35], "unit", 9)])
    assert asked == [["angriff", "angriff"]]


def test_when_the_bridge_takes_fewer_orders_than_she_gave_that_is_no_answer():
    one = lines("ANGRIFF eingereiht Tick 9: 1 Einheiten, Schlange 1")
    with pytest.raises(hands.NoAnswer):
        hands.Hands(lambda commands: one, 2).order([([34], "building", 45), ([35], "building", 46)])


def test_an_attack_goes_out_as_one_order_on_a_unit_and_needs_the_queues_answer():
    sent = []
    attack = [([36, 37, 38], "unit", 116)]
    assert hands.Hands(way_test(set(), sent), 2).order(attack) == [hands.Told("queued", None, 1)]
    assert sent == [{"player": 2, "angriff": {"einheiten": [36, 37, 38], "ziel": 116}}]
    with pytest.raises(hands.NoAnswer):
        hands.Hands(lambda commands: [RECEIPT], 2).order(attack)


def test_an_attack_on_a_unit_goes_out_in_parts_so_that_all_of_them_have_it_as_their_target():
    # one order gives him as target to as few as five men, the others walk to a tile farther out and stand about
    sent, many = [], list(range(30, 42))
    told = hands.Hands(way_test(set(), sent), 2).order(
        [(many, "unit", 116), (many, "building", 45), ([50], "unit", 9)]
    )
    given = [c["angriff"] for c in sent]
    assert [one["einheiten"] for one in given] == [many[:5], many[5:10], many[10:], many, [50]]
    assert [one.get("ziel") for one in given] == [116, 116, 116, None, 9]
    # and an order counts as given when the last of its parts goes out
    assert [(one.answer, one.place) for one in told] == [
        ("queued", 3),
        ("queued", 4),
        ("queued", 5),
    ]


def test_only_the_order_for_her_own_lord_carries_the_word_for_the_lord_lock():
    from selfaware.execution import lordschutz

    assert hands.OWN_LORD == lordschutz.LORD_MAY
    sent = []
    answers = lines(*("ANGRIFF eingereiht Tick 900: 1 Einheiten, Schlange %d" % n for n in (1, 2)))
    hands.Hands(lambda commands: sent.extend(commands) or answers, 2).order(
        [([7], "lord", 11), ([30], "unit", 11)]
    )
    orders = [c["angriff"] for c in sent if "angriff" in c]
    assert [(o["einheiten"], o["ziel"], o.get(hands.OWN_LORD)) for o in orders] == [
        ([7], 11, True),
        ([30], 11, None),
    ]


def test_an_attack_the_lord_lock_took_out_is_not_given_and_one_it_only_trimmed_is():
    # selfaware.execution.lordschutz answers in the channel, before anything reaches the game
    barred = [
        "LORDSPERRE: Angriff auf den gegnerischen Lord 11 allein mit unserem Lord verworfen (Tick 900)"
    ]
    refused = hands.Told("refused")
    assert hands.Hands(lambda commands: barred, 2).order([([32], "unit", 11)]) == [refused]
    # the other orders of the list go out all the same, each with its own place in the queue
    beside = barred + lines(
        "ANGRIFF eingereiht Tick 900: 1 Einheiten, Schlange 5",
        "ANGRIFF eingereiht Tick 900: 2 Einheiten, Schlange 6",
    )
    told = hands.Hands(lambda commands: beside, 2).order(
        [([30], "unit", 12), ([32], "unit", 11), ([33, 34], "building", 45)]
    )
    assert told == [hands.Told("queued", None, 5), refused, hands.Told("queued", None, 6)]
    trimmed = [
        "LORDSPERRE: unser Lord aus dem Angriff auf den gegnerischen Lord genommen (Tick 9700)"
    ]
    trimmed += lines("ANGRIFF eingereiht Tick 9700: 3 Einheiten, Schlange 1")
    told = hands.Hands(lambda commands: trimmed, 2).order([([7, 32, 33, 34], "unit", 11)])
    assert told == [hands.Told("queued", None, 1)]


LOOKED = "[villagestudio]: LAGEBILD Tick 1000: 84 Einheiten, 32 Gebaeude, 0 Bodenfeuer -> abzug/lagebild.txt, gebaeude.txt, feuer.txt"


def test_the_look_at_everything_asks_for_her_place_and_gives_back_the_two_tables_the_bridge_wrote():
    # the answer line is the bridge's own (probe of 24.12.2026, step 13)
    sent = []
    files = {"lagebild.txt": "tick 1000\nnr besitzer\n", "gebaeude.txt": "nr besitzer\n"}

    def send(commands):
        sent.extend(commands)
        return [LOOKED]

    h = hands.Hands(send, 2)
    assert h.everything(files.get, (336, 193)) == (files["lagebild.txt"], files["gebaeude.txt"])
    assert sent == [{"lagebild": True, "fuer": 2, "von": [336, 193]}]
    h.everything(files.get)
    assert sent[1] == {
        "lagebild": True,
        "fuer": 2,
    }  # without a keep the bridge takes its own tile to reckon from


def test_a_look_at_everything_without_the_bridges_answer_reads_no_old_tables():
    read = []
    with pytest.raises(hands.NoAnswer):
        hands.Hands(lambda commands: [RECEIPT], 2).everything(read.append, (1, 1))
    assert read == []


def test_a_bridge_loads_the_eye_only_with_the_piece_the_installer_puts_in():
    assert hands.loads_eye("local function eyeTick() end")
    assert not hands.loads_eye("-- a bridge of 08.11.2026 without the eye")


def test_commands_carry_her_place_and_an_answer_without_its_word_is_no_answer():
    sent = []

    def send(commands):
        sent.append(commands)
        return [SEARCH]

    h = hands.Hands(send, 2)
    assert h.places(HUT, (344, 195), 15, 1)[0] == (339, 200)
    search = {"spieler": 2, "mapper": 51, "groesse": 3, "x": 344, "y": 195, "r": 15, "max": 1}
    assert sent[-1] == [{"platzsuche": search}]
    with pytest.raises(hands.NoAnswer):
        h.where(41)
    assert sent[-1] == [{"gebaeude": {"typ": 41, "spieler": 2}}]
    with pytest.raises(hands.NoAnswer):
        h.where(41, everyone=True)
    assert sent[-1] == [{"gebaeude": {"typ": 41}}]
    with pytest.raises(hands.NoAnswer):
        h.cost(3)
    with pytest.raises(hands.NoAnswer):
        h.tree_list(lambda name: "")


def test_a_build_is_taken_refused_unanswered_or_without_her_stamp():
    sent = []

    def taken(commands):
        sent.append(commands)
        return [QUEUED, RECEIPT]

    assert hands.Hands(taken, 2).build(HUT, (339, 200)) is True
    assert sent[-1] == [
        {"player": 2, "baue": {"mapper": 51, "x": 339, "y": 200, "groesse": 3, "richtung": 15}}
    ]
    # Rotated-map building orientations (#443): normal=15 (MO_NONE), 7 workshops=8 (CD_UPPER_LIMIT), gates/drawbridge explicit
    for mapper, expected in (
        (51, 15),   # Woodcutter
        (54, 15),   # Hovel
        (112, 15),  # Defense Turret
        (114, 15),  # Round Tower
        (50, 8),    # Fletcher (wall-hugging workshop)
        (82, 8),    # Poleturner
        (83, 8),    # Blacksmith
        (84, 8),    # Armourer
        (85, 8),    # Tanner
        (144, 0x51),
        (145, 0x50),
        (140, 0),
        (141, 2),
        (142, 4),
        (143, 6),
    ):
        hands.Hands(taken, 2).build({"mapper": mapper, "b": 4}, (200, 200))
        assert sent[-1][0]["baue"]["richtung"] == expected, f"mapper {mapper} expected {expected}"
    assert (
        hands.Hands(lambda c: [QUEUED.replace("=true", "=false")], 2).build(HUT, (339, 200))
        is False
    )
    with pytest.raises(hands.NoAnswer):
        hands.Hands(lambda c: [RECEIPT], 2).build(HUT, (339, 200))
    warning = "[villagestudio]: ABSENDER: Eintrag 5 passt nicht (Art 28, Zustand 0) - Befehl 28 nicht gestempelt"
    with pytest.raises(hands.NotStamped):
        hands.Hands(lambda c: [warning, QUEUED], 2).build(HUT, (339, 200))


def queued(command, taken=True):
    b = command["baue"]
    return (
        "[villagestudio]: BAUE Tick 151: Mapper %d bei (%d,%d), Groesse %d, Drehung 0 - abgesetzt=%s"
        % (
            b["mapper"],
            b["x"],
            b["y"],
            b["groesse"],
            "true" if taken else "false",
        )
    )


def test_several_builds_go_out_in_one_list_and_each_has_its_own_answer():
    sent = []
    granary = {"mapper": 80, "b": 4}

    def bridge(commands):
        sent.append(commands)
        return [queued(c, taken=c["baue"]["x"] != 20) for c in commands] + [RECEIPT]

    sites = [(granary, (10, 1)), (HUT, (20, 1)), (HUT, (30, 1))]
    assert hands.Hands(bridge, 3).build_all(sites) == [True, False, True]
    assert len(sent) == 1
    assert [(c["player"], c["baue"]["mapper"], c["baue"]["x"]) for c in sent[0]] == [
        (3, 80, 10),
        (3, 51, 20),
        (3, 51, 30),
    ]


def test_the_tick_at_which_the_game_took_her_last_order_is_kept():
    h = hands.Hands(lambda c: [QUEUED, RECEIPT], 2)
    assert h.tick is None
    h.build(HUT, (339, 200))
    assert h.tick == 151


def test_a_go_with_an_answer_missing_is_no_answer_and_one_without_her_stamp_stops_her():
    # which of the orders the game took nobody can tell then: only the eye shows it
    with pytest.raises(hands.NoAnswer):
        hands.Hands(lambda c: [queued(c[0])], 2).build_all([(HUT, (1, 1)), (HUT, (9, 1))])
    warning = "[villagestudio]: ABSENDER: Eintrag 5 passt nicht (Art 28, Zustand 0) - Befehl 28 nicht gestempelt"
    with pytest.raises(hands.NotStamped):
        hands.Hands(lambda c: [queued(c[0]), warning, queued(c[1])], 2).build_all(
            [(HUT, (1, 1)), (HUT, (9, 1))]
        )


def test_the_place_search_asks_once_for_its_whole_reach_and_no_further():
    # the bridge goes outwards ring by ring: where it names fewer places than asked for, there are no more
    asked = []

    def empty(commands):
        asked.append(commands[0]["platzsuche"]["r"])
        assert len(asked) < 9, "she asks for ever"
        return [NOTHING]

    for reach in (hands.MAP_TILES, 100, 10, 0):
        assert hands.Hands(empty, 2).place(HUT, (344, 195), reach=reach) is None
    assert asked == [hands.MAP_TILES, 100, 10, 0]


def test_skipped_places_do_not_hide_the_ones_behind_them():
    # the bridge stops at "max" places; with the nearest ones skipped she has to ask for more (checker, 23.12.2026)
    h = hands.Hands(row(40), 2)
    assert h.place(HUT, (100, 100)) == (101, 100)
    skip = {(100 + i, 100) for i in range(1, 9)}
    assert h.place(HUT, (100, 100), skip) == (109, 100)
    assert h.place(HUT, (100, 100), {(100 + i, 100) for i in range(1, 41)}) is None
    assert h.place(HUT, (100, 100), {(100 + i, 100) for i in range(1, 16)}) == (116, 100)


def test_places_a_search_of_this_view_has_named_are_looked_through_before_the_game_is_asked_again():
    asked, names = [], row(40)

    def bridge(commands):
        asked.append(commands[0]["platzsuche"])
        return names(commands)

    h, known, taken = hands.Hands(bridge, 2), {}, []

    def beside(place):  # three tiles wide each: the next one starts where the last one ends
        return all(abs(place[0] - x) >= 3 for x in taken)

    for _ in range(4):
        taken.append(h.place(HUT, (100, 100), fits=beside, known=known)[0])
    assert taken == [101, 104, 107, 110]
    assert len(asked) == 1  # one question named the places of all four
    # another building, or the same one at another spot, is a question of its own
    h.place({"mapper": 54, "b": 4}, (100, 100), fits=beside, known=known)
    h.place(HUT, (150, 100), known=known)
    assert [(a["mapper"], a["x"]) for a in asked] == [(51, 100), (54, 100), (51, 150)]


def test_a_place_that_is_taken_by_now_is_passed_over_without_another_question():
    asked, names = [], row(280)

    def bridge(commands):
        asked.append(commands[0]["platzsuche"]["max"])
        return names(commands)

    h, known = hands.Hands(bridge, 2), {}
    assert h.place(HUT, (100, 100), known=known) == (101, 100)
    # nor does it come back from memory
    assert h.place(HUT, (100, 100), {(101, 100)}, known=known) == (102, 100)
    assert h.place(HUT, (100, 100), {(101, 100), (102, 100)}, known=known) == (103, 100)
    assert asked == [hands.CHOICE]


def test_a_test_that_refuses_a_whole_stretch_of_land_asks_for_twice_as_many_more_each_time():
    asked, land = [], [(x, y) for y in range(195, 205) for x in range(50, 350)]

    def bridge(commands):
        asked.append(commands[0]["platzsuche"]["max"])
        free = land[: asked[-1]]
        named = " ".join("(%d,%d)" % place for place in free)
        return ["PLATZSUCHE um (50,195): %d frei von 9 geprueft: %s" % (len(free), named), RECEIPT]

    behind = land[5 * hands.CHOICE :]
    found = hands.Hands(bridge, 2).place(HUT, (50, 195), fits=lambda p: p in behind)
    assert found == behind[0]
    assert asked == [hands.CHOICE, 3 * hands.CHOICE, 7 * hands.CHOICE]


def test_a_spot_whose_places_have_all_been_named_is_not_asked_about_again():
    asked, names = [], row(3)

    def bridge(commands):
        asked.append(commands[0]["platzsuche"]["x"])
        return names(commands)

    h, known = hands.Hands(bridge, 2), {}
    nowhere = {"fits": lambda place: False, "known": known}
    assert h.place(HUT, (100, 100), **nowhere) is None
    assert h.place(HUT, (100, 100), **nowhere) is None
    assert h.place(HUT, (100, 100), known=known) == (101, 100)
    assert asked == [100]
    # a wider reach is another question
    assert h.place(HUT, (100, 100), reach=50, **nowhere) is None
    assert asked == [100, 100]


def test_a_search_without_an_answer_is_no_answer_and_remembers_nothing():
    known = {}
    with pytest.raises(hands.NoAnswer):
        hands.Hands(lambda c: [RECEIPT], 2).place(HUT, (344, 195), known=known)
    assert known == {}


def test_a_sale_is_one_trade_command_for_her_place_with_sell_and_the_ware():
    # altbestand 4: game command 38, values [0 buy / 1 sell, ware], five pieces per command
    sent = []

    def bridge(commands):
        sent.extend(commands)
        return ["[villagestudio]: SPIELBEFEHL Tick 9: Nr 38 Werte [1] - abgesetzt=true"]

    assert hands.Hands(bridge, 2).sell(13) is True
    assert sent == [{"player": 2, "spielbefehl": {"nr": 38, "werte": [1, 13]}}]
    refused = ["[villagestudio]: SPIELBEFEHL Tick 9: Nr 38 Werte [1] - abgesetzt=false"]
    assert hands.Hands(lambda commands: refused, 2).sell(13) is False


def test_lots_are_bought_in_one_list_one_command_each_and_the_ones_the_game_took_are_counted():
    sent = []

    def bridge(commands):
        sent.append(commands)
        line = "[villagestudio]: SPIELBEFEHL Tick 9: Nr 38 Werte [0] - abgesetzt=%s"
        return [line % ("true" if i < 3 else "false") for i in range(len(commands))]

    assert hands.Hands(bridge, 2).buy(2, 5) == 3
    assert sent == [[{"player": 2, "spielbefehl": {"nr": 38, "werte": [0, 2]}}] * 5]
    assert hands.Hands(bridge, 2).buy(2) == 1 and len(sent[-1]) == 1
    with pytest.raises(hands.NoAnswer):
        hands.Hands(lambda commands: [RECEIPT], 2).buy(2, 2)


def test_the_apple_trees_of_the_list_come_with_their_stage_and_no_woodcutter_is_sent_to_one():
    # measured 24.12.2026 (team probe 8): the rows of kind 15 are the trees of apple farms
    text = (
        TREE_HEAD
        + "\n"
        + "\n".join(
            [
                "1 15 2 145 237 3 9 9 3",  # an apple tree, ripe - it reads like a tree with wood left
                "2 15 2 149 233 0 0 0 3",
                "3 2 2 100 100 3 9 9 3",  # a tree a woodcutter fells
            ]
        )
    )
    assert hands.apple_trees(text) == {(145, 237): 3, (149, 233): 0}
    assert hands.trees(text) == [(100, 100)]
    assert hands.apple_trees("nr x y\n1 2 3\n") == {}  # a list without the columns names none


def test_an_attack_on_a_building_is_one_order_for_her_place_with_the_buildings_number():
    # team probe 11 (24.12.2026): the game took it for slaves 114 tiles away, and they walked there by themselves
    sent = []

    def bridge(commands):
        sent.extend(commands)
        return ["[villagestudio]: ANGRIFF eingereiht Tick 700: 3 Einheiten, Schlange 3"]

    told = hands.Hands(bridge, 2).order([([74, 75, 76], "building", 45)])
    assert sent == [{"player": 2, "angriff": {"einheiten": [74, 75, 76], "gebaeude": 45}}]
    assert told == [hands.Told("queued", None, 3)]


def test_a_wall_is_dragged_like_the_click_and_what_stands_is_read_from_the_games_map_of_ways():
    # tried in vanilla 25.12.2026 (team probes 19 and 20): game command 25 put eight tiles of height 98 in one drag,
    # and each of them carried the wall bit (0x100) in the bridge's map of ways
    sent = []

    def send(commands):
        sent.extend(commands)
        return ["SPIELBEFEHL Tick 3: Nr 25 Werte [10] - abgesetzt=true WEGKARTE Tick 3"]

    h = hands.Hands(send, 2)
    assert h.wall((10, 20), (13, 20), 4) is True
    assert sent[0] == {"player": 2, "spielbefehl": {"nr": 25, "werte": [10, 20, 13, 20, 25, 4]}}
    ways = (
        "tick 5 x0=9 y0=19 x1=11 y1=20\n"
        "1:0:0:0:8:0 1:0:0:100:98:0 0:7:0:8100:68:19\n"
        "1:0:0:40008000:0:0 1:0:0:0:8:0 1:0:0:c000:8:0\n"
    )
    assert h.walls(lambda name: ways, (9, 19), (11, 20)) == {(10, 19), (11, 19)}
    assert sent[1] == {"wegkarte": {"x0": 9, "y0": 19, "x1": 11, "y1": 20}}
    assert hands.wall_tiles("tick 5 x0=0 y0=0 x1=0 y1=0\n1:0:0:0:8:0\n") == set()


# --- her ring: walls, gate, bridge and moat (ai/brain/ring.py names the parts) ---


def part(kind, mapper, start, end=None, turn=0, tiles=1):
    return types.SimpleNamespace(
        kind=kind, mapper=mapper, turn=turn, start=start, end=end or start, tiles=tiles
    )


def takes_all_but(refused, sent):
    """A bridge that answers for builds and for game commands and takes all but the ones at these places in the list."""

    def bridge(commands):
        sent.append(commands)
        lines = []
        for i, command in enumerate(commands):
            taken = "false" if i in refused else "true"
            if "baue" in command:
                lines.append("[villagestudio]: BAUE Mapper 1 bei (1,1) - abgesetzt=%s" % taken)
            elif "spielbefehl" in command:
                lines.append("[villagestudio]: SPIELBEFEHL Tick 1: Nr 1 - abgesetzt=%s" % taken)
        return lines

    return bridge


def test_the_parts_of_her_ring_go_out_as_drags_of_wall_and_as_two_houses():
    sent = []
    h = hands.Hands(takes_all_but({1}, sent), 2)
    parts = [
        part("wall", 46, (190, 180), (190, 188), tiles=9),
        part("gate", 144, (186, 189), turn=0x51),
        part("bridge", 105, (186, 184), turn=4),
        part("second", 25, (200, 180), (203, 180), tiles=4),
    ]
    assert h.masonry(parts) == 3  # the gate was not taken
    ((wall, gate, bridge, second),) = sent
    assert wall == {"player": 2, "spielbefehl": {"nr": 25, "werte": [190, 180, 190, 188, 46, 9]}}
    house = {"mapper": 144, "x": 186, "y": 189, "groesse": 5, "richtung": 0x51}
    assert gate == {"player": 2, "baue": house}
    assert bridge["baue"] == dict(house, mapper=105, y=184, richtung=4)
    assert second["spielbefehl"]["werte"] == [200, 180, 203, 180, 25, 4]


def test_the_moat_brush_marks_ground_and_takes_marks_back():
    sent = []
    h = hands.Hands(takes_all_but((), sent), 2)
    assert h.mark_moat([((190, 180), 0), ((193, 180), 1)]) == 2
    assert [c["spielbefehl"] for c in sent[0]] == [
        {"nr": 21, "werte": [190, 180, 0, 0x40000000, 0]},
        {"nr": 21, "werte": [193, 180, 0, 0x40000000, 1]},
    ]  # the fourth value names the moat, and no other flag may stand in it


def test_a_ring_the_bridge_does_not_answer_for_in_full_counts_as_no_answer():
    def deaf(commands):
        return takes_all_but((), [])(commands[:-1])

    with pytest.raises(hands.NoAnswer):
        hands.Hands(deaf, 2).mark_moat([((190, 180), 0), ((193, 180), 0)])


@pytest.mark.parametrize(("what", "word"), [("dig", "graben"), ("fill", "zuschuetten")])
def test_her_slaves_are_sent_to_a_tile_of_a_moat_to_dig_it_or_to_fill_it_in(what, word):
    sent = []

    def bridge(commands):
        sent.extend(commands)
        return ["[villagestudio]: ANGRIFF eingereiht Tick 9: 2 Einheiten, Schlange 1"]

    [told] = hands.Hands(bridge, 2).order([([70, 71], what, (190, 180))])
    assert told.answer == "queued"
    assert sent == [{"player": 2, "angriff": {"einheiten": [70, 71], word: [190, 180]}}]


def test_every_tree_comes_with_its_state_and_its_kind():
    table = "nr x y zustand stufe holz art\n1 150 160 2 3 0 4\n2 151 160 5 1 9 7\n"
    line = "[villagestudio]: ROHSTOFFKARTE (0,0)-(0,0): .=1 -> abzug/baeume.txt"
    h = hands.Hands(lambda commands: [line], 2)
    assert h.tree_kinds({"baeume.txt": table}.get) == [[150, 160, 2, 4], [151, 160, 5, 7]]


def test_the_first_walk_of_a_new_shooter_goes_as_the_games_own_move_command():
    sent = []
    h = hands.Hands(way_test(FIRE, sent), 2)
    assert h.order([([30], "first", (140, 284)), ([31], "walk", (140, 284))])[0].answer == "queued"
    walks = [c["angriff"] for c in sent if "lauf" in c.get("angriff", {})]
    assert walks == [
        {"einheiten": [30], "lauf": [140, 284], "wieKlick": True},
        {"einheiten": [31], "lauf": [140, 284]},
    ]


def test_who_is_at_blows_gets_away_by_the_games_own_move_command_and_goes_on_the_direct_way():
    """Men who were called back from a lord stood at him until they had fallen: the direct way takes nobody out of a fight."""
    sent, to = [], [140, 284]
    men = {30: {hands.STATE: hands.FIGHTS}, 31: {hands.STATE: 101}}
    h = hands.Hands(way_test(set(), sent, None, men), 2)
    assert h.order([([30, 31], "walk", tuple(to))])[0].answer == "queued"
    assert [c["angriff"] for c in sent if "lauf" in c.get("angriff", {})] == [
        {"einheiten": [30], "lauf": to, "wieKlick": True},
        {"einheiten": [30], "lauf": to},
        {"einheiten": [31], "lauf": to},
    ]
    # who goes at somebody else is not told to get away first
    sent.clear()
    h.order([([30], "unit", 116)])
    assert [c["angriff"] for c in sent if "angriff" in c] == [{"einheiten": [30], "ziel": 116}]


def test_only_who_is_still_her_slave_becomes_a_peasant_again():
    # a number may have gone to somebody else since she looked: an enemy's man must not hear it, nor one of hers who fights
    mine = {hands.WHO: 1, hands.OWNER: 2, hands.KIND: 71}
    men = {
        30: mine,
        31: mine | {hands.OWNER: 3},
        32: mine | {hands.KIND: 73},
        33: mine | {hands.DYING: 1},
        34: mine | {hands.WHO: 0},
    }
    sent = []

    def send(commands):
        sent.extend(commands)
        if "aufloesen" in commands[0]:
            return lines("AUFLOESEN Tick 10: 1 Einheiten: 30=1")
        said = ["PEEK 0x%08X: 0000000A" % hands.GAME_TICK]
        for nr, his in men.items():
            for field in (hands.WHO, hands.OWNER, hands.KIND, hands.DYING):
                said.append(
                    "PEEK 0x%08X: %08X"
                    % (hands.UNITS + nr * hands.UNIT_SIZE + field, his.get(field, 0))
                )
        return lines(*said)

    h = hands.Hands(send, 2)
    assert h.disband([30, 31, 32, 33, 34], 71) == [30]
    assert sent[-1] == {"player": 2, "aufloesen": {"nr": [30]}}
    told = len(sent)
    assert h.disband([31, 32], 71) == []
    assert not any("aufloesen" in command for command in sent[told:])
