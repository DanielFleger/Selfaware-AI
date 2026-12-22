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


def test_taking_over_writes_the_human_entry_first_and_needs_all_three_answers():
    # the three places the bridge named on 22.12.2026 for place 2: 0x0191DE18, 0x011654E0, 0x0191DE84
    commands = hands.take_over_commands(2)
    assert [c["poke"] for c in commands] == [0x0191DE18, 0x011654E0, 0x0191DE84]
    assert [c["wert"] for c in commands] == [1, 0, 0]

    sent = []

    def answers(commands):
        sent.append(commands[0]["poke"])
        return [
            "[villagestudio]: POKE 0x%08X: 17 -> %d" % (commands[0]["poke"], commands[0]["wert"]),
            RECEIPT,
        ]

    hands.Hands(answers, 2).take_over()
    assert sent == [0x0191DE18, 0x011654E0, 0x0191DE84]

    def second_is_silent(commands):
        if commands[0]["poke"] == 0x011654E0:
            return []
        return answers(commands)

    with pytest.raises(hands.NoAnswer):
        hands.Hands(second_is_silent, 2).take_over()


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
