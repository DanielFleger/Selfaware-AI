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


def test_trees_are_read_from_the_bridges_list():
    text = (
        "nr art zustand x y stufe rest voll groesse\n1 10 2 33 230 4 0 0 0\n2 10 2 39 236 4 0 0 0\n"
    )
    assert hands.trees(text) == [(33, 230), (39, 236)]
    assert hands.nearest(hands.trees(text), (40, 240)) == (39, 236)
    assert hands.nearest([], (40, 240)) is None
    assert hands.distance((134, 135), (344, 195)) == 210


def test_a_build_counts_only_when_the_eye_shows_one_more():
    before = {"buildings": {"2:3": 0, "1:3": 4}}
    assert hands.confirmed(before, {"buildings": {"2:3": 1, "1:3": 4}}, 2, 3)
    assert not hands.confirmed(before, {"buildings": {"2:3": 0, "1:3": 5}}, 2, 3)
    assert not hands.confirmed({"buildings": {}}, {"buildings": {}}, 2, 3)
    assert not hands.confirmed({"buildings": {"2:3": 2}}, {"buildings": {"2:3": 1}}, 2, 3)


def test_taking_over_is_one_write_the_human_entry_and_needs_its_answer():
    # measured 24.12.2026: the entry alone silences the built-in computer player, and a save of that state loads. The two
    # further writes of the older take-over (AI type and computer player to 0) made a loaded match end within 9 ticks.
    commands = hands.take_over_commands(2)
    assert commands == [{"poke": 0x0191DE18, "wert": 1}]

    def answers(commands):
        return [
            "[villagestudio]: POKE 0x%08X: -1 -> %d" % (commands[0]["poke"], commands[0]["wert"]),
            RECEIPT,
        ]

    hands.Hands(answers, 2).take_over()
    with pytest.raises(hands.NoAnswer):
        hands.Hands(lambda commands: [RECEIPT], 2).take_over()


def test_giving_a_place_back_is_one_write_the_human_entry_gone_again():
    # for a game she finds she cannot play in: the place the eye made hers has its built-in computer player again
    assert hands.give_back_commands(2) == [{"poke": 0x0191DE18, "wert": -1}]
    sent = []

    def answers(commands):
        sent.extend(commands)
        return [
            "[villagestudio]: POKE 0x%08X: 1 -> %d" % (commands[0]["poke"], commands[0]["wert"])
        ]

    hands.Hands(answers, 2).give_back()
    assert sent == [{"poke": 0x0191DE18, "wert": -1}]
    with pytest.raises(hands.NoAnswer):
        hands.Hands(lambda commands: [RECEIPT], 2).give_back()


def place(entry, computer, kind):
    return {"human_entry": entry, "current_ai": computer, "ai_type": kind}


@pytest.mark.parametrize(
    "fields, reads",
    [
        ((1, 0, 0), "human"),  # measured 24.12.2026: the human's place
        ((-1, 1, 2), "computer"),  # the Rat's place
        ((1, 1, 2), "held"),  # the Rat's place with the entry written
        ((-1, 16, 17), "computer"),
        ((1, 16, 17), "held"),
        ((-1, 0, 0), None),  # her older three-write take-over after a load: nobody for the game
        ((0, 0, 0), None),
        ((7, 1, 2), None),  # another entry: a player of a network game
        ((-1, 16, 0), None),  # the fields do not agree
        ((-1, 16, 16), None),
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
        beside = ("player", "wert", "fuer", "von")
        sent.extend(word for command in commands for word in command if word not in beside)
        return [
            "POKE 0x0191DE18 GEBAEUDE: KOSTEN Typ 3: Holz 3->3 PLATZSUCHE geprueft: (1,1) BAUE abgesetzt=true "
            "ROHSTOFFKARTE LAGEBILD"
        ]

    h = hands.Hands(send, 2)
    h.take_over()
    h.cost(3)
    h.where(3)
    h.places(HUT, (1, 1), 15, 1)
    h.build(HUT, (1, 1))
    h.tree_list(lambda name: "")
    h.everything(lambda name: "", (1, 1))
    assert set(sent) == set(hands.COMMANDS)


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
