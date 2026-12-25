"""SamurAI's hands (ai/hands/hands.py): reading the bridge's answers and building the commands, without the game.

The line formats are the bridge's own (logik.lua); the single lines are real answers from the probe matches of 22. and
23.12.2026 in the vanilla instance."""

import importlib.util
from pathlib import Path

import pytest

PATH = Path(__file__).resolve().parent.parent / "ai" / "hands" / "hands.py"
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

    def send(commands):
        p = commands[0]["platzsuche"]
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


def test_a_tree_list_without_the_columns_she_needs_names_no_tree():
    assert hands.trees("nr art x y\n1 2 5 5\n") == []
    assert hands.trees("") == []


def test_a_build_counts_only_when_the_eye_shows_one_more():
    before = {"buildings": {"2:3": 0, "1:3": 4}}
    assert hands.confirmed(before, {"buildings": {"2:3": 1, "1:3": 4}}, 2, 3)
    assert not hands.confirmed(before, {"buildings": {"2:3": 0, "1:3": 5}}, 2, 3)
    assert not hands.confirmed({"buildings": {}}, {"buildings": {}}, 2, 3)
    assert not hands.confirmed({"buildings": {"2:3": 2}}, {"buildings": {"2:3": 1}}, 2, 3)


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
            "abgesetzt=true ROHSTOFFKARTE LAGEBILD WERBE SPIELBEFEHL WEGTEST 7: 1 ANGRIFF eingereiht PEEK WEGKARTE"
        ]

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
    h.move([7], (5, 5))
    h.attack([7], 9)
    h.prices()
    h.walls(lambda name: "tick 1 x0=1 y0=1 x1=1 y1=1\n0:0:0:0:8:0\n", (1, 1), (1, 1))
    assert set(sent) == set(hands.COMMANDS)


COST_LINE = "KOSTEN Typ %d: Holz %d->%d, Stein %d->%d, Eisen 0->0, Pech 0->0, Gold %d->%d"  # source: logik.lua kostenBefehl


def test_everything_a_building_costs_is_read_from_the_games_own_table():
    sent = []

    def answers(commands):
        sent.extend(commands)
        return lines(COST_LINE % (12, 20, 20, 0, 0, 100, 100))  # a fletcher's workshop in vanilla

    assert hands.Hands(answers, 2).price(12) == {
        "wood": 20,
        "stone": 0,
        "iron": 0,
        "pitch": 0,
        "gold": 100,
    }
    assert sent == [{"kosten": {"typ": 12}}]
    assert (
        hands.full_cost(lines("KOSTEN Typ 3: Holz 3->3")) is None
    )  # a bridge that names the wood only
    with pytest.raises(hands.NoAnswer):
        hands.Hands(lambda commands: lines("QUITTUNG 1"), 2).price(12)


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
        (lambda h: h.attack([7], 9), "ANGRIFF eingereiht Tick 9: 1 Einheiten, Schlange 1"),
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


def way_test(refused, sent):
    """Stands in for the bridge's way test and its queue: takes every tile but the `refused` ones."""

    def answers(commands):
        sent.extend(commands)
        out = []
        for c in commands:
            if "wegtest" in c:
                bits = "".join("0" if tuple(p) in refused else "1" for p in c["wegtest"]["punkte"])
                out.append(
                    "WEGTEST %d: %s (Typ 37, altes Laufziel (1,1) zurueck)"
                    % (c["wegtest"]["nr"], bits)
                )
            if "laufDirekt" in c:
                out.append("LAUFDIREKT: true")
            if "angriff" in c:
                out.append(
                    "ANGRIFF eingereiht Tick 9: %d Einheiten, Schlange 1"
                    % len(c["angriff"]["einheiten"])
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


def test_a_move_goes_to_the_nearest_tile_the_game_takes_the_direct_way_with_her_place():
    sent = []
    h = hands.Hands(way_test(FIRE, sent), 2)
    assert h.move([30, 31], (140, 284)) == (140, 284)  # a tile the game takes: straight there
    walk = [c for c in sent if "angriff" in c][-1]
    assert walk == {"player": 2, "angriff": {"einheiten": [30, 31], "lauf": [140, 284]}}
    assert sent[sent.index(walk) - 1] == {"laufDirekt": True}  # in the same list, right before
    spot = h.move([30, 31], (134, 279))  # the middle of the camp fire: the nearest tile beside it
    assert spot not in FIRE and hands.distance(spot, (134, 279)) == 1
    assert [c for c in sent if "angriff" in c][-1]["angriff"]["lauf"] == list(spot)
    assert all(c["wegtest"]["nr"] == 30 and c["player"] == 2 for c in sent if "wegtest" in c)


def test_where_the_game_takes_no_tile_near_there_nothing_is_sent():
    sent = []
    everything = set(hands.rings((50, 50), hands.WIDE))
    assert hands.Hands(way_test(everything, sent), 2).move([30], (50, 50)) is None
    assert [c for c in sent if "angriff" in c or "laufDirekt" in c] == []
    asked = [len(c["wegtest"]["punkte"]) for c in sent]
    assert asked == [
        (2 * hands.NEAR + 1) ** 2,
        (2 * hands.WIDE + 1) ** 2,
    ]  # close by first, then wide


def test_a_tile_just_beyond_the_first_rings_is_found_by_the_wide_test():
    sent = []
    close = set(hands.rings((50, 50), hands.NEAR))
    spot = hands.Hands(way_test(close, sent), 2).move([30], (50, 50))
    assert hands.distance(spot, (50, 50)) == hands.NEAR + 1


def test_a_way_test_for_a_unit_that_is_not_hers_finds_no_tile_and_one_without_an_answer_is_no_answer():
    refuses = lambda commands: lines("WEGTEST 30: keine eigene Einheit")  # noqa: E731
    assert hands.Hands(refuses, 2).move([30], (5, 5)) is None
    with pytest.raises(hands.NoAnswer):
        hands.Hands(lambda commands: [RECEIPT], 2).move([30], (5, 5))


def test_an_attack_goes_out_as_one_order_on_a_unit_and_needs_the_queues_answer():
    sent = []
    h = hands.Hands(way_test(set(), sent), 2)
    assert h.attack([36, 37, 38], 116) is True
    assert sent == [{"player": 2, "angriff": {"einheiten": [36, 37, 38], "ziel": 116}}]
    with pytest.raises(hands.NoAnswer):
        hands.Hands(lambda commands: [RECEIPT], 2).attack([36], 116)


def test_an_attack_the_lord_lock_took_out_is_not_given_and_one_it_only_trimmed_is():
    # selfaware.execution.lordschutz answers in the channel, before anything reaches the game
    barred = [
        "LORDSPERRE: Angriff auf den gegnerischen Lord 11 vor Tick 9600 verworfen (Tick 900, 1 Einheiten)"
    ]
    assert hands.Hands(lambda commands: barred, 2).attack([32], 11) is False
    trimmed = [
        "LORDSPERRE: unser Lord aus dem Angriff auf den gegnerischen Lord genommen (Tick 9700)"
    ]
    trimmed += lines("ANGRIFF eingereiht Tick 9700: 3 Einheiten, Schlange 1")
    assert hands.Hands(lambda commands: trimmed, 2).attack([7, 32, 33, 34], 11) is True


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
        {"player": 2, "baue": {"mapper": 51, "x": 339, "y": 200, "groesse": 3, "richtung": 0}}
    ]
    assert (
        hands.Hands(lambda c: [QUEUED.replace("=true", "=false")], 2).build(HUT, (339, 200))
        is False
    )
    with pytest.raises(hands.NoAnswer):
        hands.Hands(lambda c: [RECEIPT], 2).build(HUT, (339, 200))
    warning = "[villagestudio]: ABSENDER: Eintrag 5 passt nicht (Art 28, Zustand 0) - Befehl 28 nicht gestempelt"
    with pytest.raises(hands.NotStamped):
        hands.Hands(lambda c: [warning, QUEUED], 2).build(HUT, (339, 200))


def test_the_place_search_widens_up_to_its_reach_and_no_further():
    radii = []

    def empty(commands):
        radii.append(commands[0]["platzsuche"]["r"])
        return [NOTHING]

    assert hands.Hands(empty, 2).place(HUT, (344, 195)) is None
    assert radii[0] == hands.BRIDGE_RADIUS and radii[-1] == hands.MAP_TILES
    assert radii == sorted(set(radii))

    radii.clear()
    assert hands.Hands(empty, 2).place(HUT, (344, 195), reach=100) is None
    assert radii == [15, 30, 60, 100]

    radii.clear()
    assert hands.Hands(empty, 2).place(HUT, (344, 195), reach=10) is None
    assert radii == [10]


def test_skipped_places_do_not_hide_the_ones_behind_them():
    # the bridge stops at "max" places; with the nearest ones skipped she has to ask for more (checker, 23.12.2026)
    h = hands.Hands(row(40), 2)
    assert h.place(HUT, (100, 100)) == (101, 100)
    skip = {(100 + i, 100) for i in range(1, 9)}
    assert h.place(HUT, (100, 100), skip) == (109, 100)
    assert h.place(HUT, (100, 100), {(100 + i, 100) for i in range(1, 41)}) is None
    assert h.place(HUT, (100, 100), {(100 + i, 100) for i in range(1, 16)}) == (116, 100)


def test_a_search_without_an_answer_says_whether_it_was_a_wide_one():
    with pytest.raises(hands.NoAnswer) as near:
        hands.Hands(lambda c: [RECEIPT], 2).place(HUT, (344, 195))
    assert near.value.wide is False

    def silent_when_wide(commands):
        return [NOTHING] if commands[0]["platzsuche"]["r"] == hands.BRIDGE_RADIUS else [RECEIPT]

    with pytest.raises(hands.NoAnswer) as far:
        hands.Hands(silent_when_wide, 2).place(HUT, (344, 195))
    assert far.value.wide is True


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

    h = hands.Hands(bridge, 2)
    h.raze([74, 75, 76], 45)
    assert sent == [{"player": 2, "angriff": {"einheiten": [74, 75, 76], "gebaeude": 45}}]
    assert h.queue == 3
    with pytest.raises(hands.NoAnswer):
        hands.Hands(lambda commands: ["[villagestudio]: QUITTUNG 1"], 2).raze([74], 45)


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
