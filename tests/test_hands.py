"""SamurAI's hands (ai/hands/hands.py): reading the bridge's answers and building the commands, without the game.

The lines are real answers of the bridge from the probe match of 22.12.2026 in the vanilla instance."""

import importlib.util
from pathlib import Path

PATH = Path(__file__).resolve().parent.parent / "ai" / "hands" / "hands.py"
spec = importlib.util.spec_from_file_location("samurai_hands", PATH)
hands = importlib.util.module_from_spec(spec)
spec.loader.exec_module(hands)

SEARCH = (
    "[villagestudio]: PLATZSUCHE Mapper 51 Groesse 3 um (344,195): 8 frei von 102 geprueft: "
    "(339,200) (340,200) (341,200) (342,200) (343,190) (343,200) (344,190) (344,200)"
)
NOTHING = "[villagestudio]: PLATZSUCHE Mapper 72 Groesse 10 um (344,195): 0 frei von 961 geprueft: "
LORDS = [
    "[villagestudio]: LORD 24: Spieler 1 bei (130,142), Leben 150000 von 150000",
    "[villagestudio]: LORD 26: Spieler 2 bei (344,195), Leben 150000 von 150000",
    "[villagestudio]: LORDS: 2 gefunden (Tick 101).",
]
HUT = {"mapper": 51, "b": 3}


def test_the_centre_of_a_place_search_is_not_a_free_place():
    places = hands.free_places([SEARCH, "[villagestudio]: QUITTUNG 14383843849"])
    assert places[0] == (339, 200)
    assert (344, 195) not in places
    assert len(places) == 8


def test_a_search_that_found_nothing_gives_no_place():
    assert hands.free_places([NOTHING]) == []


def test_lords_are_read_per_place():
    assert hands.lords(LORDS) == {1: (130, 142), 2: (344, 195)}
    assert hands.lords(["[villagestudio]: LORDS: 0 gefunden (Tick 1)."]) == {}


def test_buildings_are_read_with_number_and_place():
    lines = [
        "[villagestudio]: GEBAEUDE 7: Typ 41, Spieler 2, Ort (340,196), Eingang (343,199)",
        "[villagestudio]: GEBAEUDE: 1 gefunden.",
    ]
    assert hands.buildings(lines) == [(7, 340, 196)]
    assert hands.buildings(["[villagestudio]: GEBAEUDE: 0 gefunden."]) == []


def test_the_wood_cost_is_read_from_the_games_answer():
    line = "[villagestudio]: KOSTEN Typ 3: Holz 3->3, Stein 0->0, Eisen 0->0, Pech 0->0, Gold 0->0"
    assert hands.wood_cost([line]) == 3
    assert hands.wood_cost(["[villagestudio]: QUITTUNG 1"]) is None


def test_trees_are_read_from_the_bridges_list():
    text = (
        "nr art zustand x y stufe rest voll groesse\n1 10 2 33 230 4 0 0 0\n2 10 2 39 236 4 0 0 0\n"
    )
    assert hands.trees(text) == [(33, 230), (39, 236)]
    assert hands.nearest(hands.trees(text), (40, 240)) == (39, 236)
    assert hands.nearest([], (40, 240)) is None


def test_taking_over_writes_the_human_entry_first():
    # the three places the bridge named on 22.12.2026 for place 2: 0x0191DE18, 0x011654E0, 0x0191DE84
    commands = hands.take_over_commands(2)
    assert [c["poke"] for c in commands] == [0x0191DE18, 0x011654E0, 0x0191DE84]
    assert [c["wert"] for c in commands] == [1, 0, 0]


def test_a_build_counts_only_when_the_eye_shows_one_more():
    before = {"buildings": {"2:3": 0, "1:3": 4}}
    assert hands.confirmed(before, {"buildings": {"2:3": 1, "1:3": 4}}, 2, 3)
    assert not hands.confirmed(before, {"buildings": {"2:3": 0, "1:3": 5}}, 2, 3)
    assert not hands.confirmed({"buildings": {}}, {"buildings": {}}, 2, 3)


def test_commands_carry_her_place_and_the_chosen_place():
    sent = []

    def send(commands):
        sent.append(commands)
        return [SEARCH]

    h = hands.Hands(send, 2)
    assert h.places(HUT, (344, 195))[0] == (339, 200)
    assert sent[-1] == [
        {"platzsuche": {"spieler": 2, "mapper": 51, "groesse": 3, "x": 344, "y": 195}}
    ]
    h.build(HUT, (339, 200))
    assert sent[-1] == [
        {"player": 2, "baue": {"mapper": 51, "x": 339, "y": 200, "groesse": 3, "richtung": 0}}
    ]


def test_the_place_search_widens_until_the_map_is_covered_and_skips_bad_places():
    radii = []

    def empty(commands):
        radii.append(commands[0]["platzsuche"]["r"])
        return [NOTHING]

    assert hands.Hands(empty, 2).place(HUT, (344, 195)) is None
    assert radii[0] == hands.BRIDGE_RADIUS
    assert radii == sorted(radii) and len(set(radii)) == len(radii)
    assert radii[-1] >= hands.MAP_TILES > radii[-2]

    h = hands.Hands(lambda commands: [SEARCH], 2)
    assert h.place(HUT, (344, 195)) == (339, 200)
    assert h.place(HUT, (344, 195), skip={(339, 200), (340, 200)}) == (341, 200)
